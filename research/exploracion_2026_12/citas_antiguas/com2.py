"""Mismo circuito para citas antiguas (1975-2009) y modernas (2010-2026): tiempo ERA5 -> señales -> nota de cada modelo."""
import sys,os,json,glob,numpy as np,warnings; warnings.filterwarnings('ignore')
from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; S=RP+'data/raw/exploracion/'  # vie/ (este estudio), bol2/ (boletus) y nc/ (níscalo y cardo) cuelgan de aquí
os.makedirs(S+'vie',exist_ok=True); os.chdir(S+'vie')
if not os.path.lexists('dem'): os.symlink('../bol2/dem','dem')
sys.path[:0]=[RP+'src',RP+'scripts',RP+'research/exploracion_2026_12',RP+'research/exploracion_2026_12/niscalo_cardo']
from datetime import date,timedelta
import train_shadow_model as ts, run_honest_validation as hv; from boletus_madrid.model import shadow as sh, suitability as su; from boletus_madrid.config import load_species_profiles; from app import tz
from numpy.lib.stride_tricks import sliding_window_view as sw
PR=load_species_profiles(); SP=['edulis','pinophilus','aereus','reticulatus','niscalo','cardo']; FC=dict(edulis=60.,pinophilus=60.,aereus=60.,reticulatus=60.,niscalo=55.,cardo=5.)
gc=lambda la,lo:(int(round((la-36)/.25)),int(round((lo+10)/.25)))
class Per:
    def __init__(s,viejas):
        s.v=viejas; s.D0=date(1974,1,1) if viejas else date(2009,1,1); fin=date(2009,12,31) if viejas else date(2026,12,10); s.Y=range(1975,2010) if viejas else range(2010,2027)
        s.N=(fin-s.D0).days+1; s.doy=np.array([(s.D0+timedelta(days=i)).timetuple().tm_yday for i in range(s.N)])
    di=lambda s,iso:(date.fromisoformat(iso)-s.D0).days
    def tiempo(s,cells):
        """P,T,TN,TX,S1,ST por celda y día"""
        if s.v:
            C={tuple(c):i for i,c in enumerate(json.load(open(S+'vie/era/celdas.json')))}; ix=[C[c] for c in cells]; g=lambda k:np.concatenate([np.load(f'{S}vie/era/{k}_{y}.npy')[:,ix] for y in range(1974,2010)],2); t=g('t'); return dict(P=g('p')[0],T=t[0],TN=t[1],TX=t[2],S1=g('sm1')[0],ST=g('st2')[0])
        ix=np.array(cells); W={}; E0=(s.D0-date(1970,1,1)).days
        for k,ch,v in(('p',1,('P',)),('t',3,('T','TN','TX')),('sm1',1,('S1',)),('st2',1,('ST',))):
            A=np.full((ch,len(cells),s.N),np.nan,np.float32)
            for f in glob.glob(f'{S}bol2/era/{k}_*.npy'):
                d=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[:,ix[:,0],ix[:,1]]; n=a.shape[2]; p=max(0,-d); e=min(n,s.N-d)
                if e>p: b=a[:,:,p:e]; ds=A[:,:,d+p:d+e]; ok=np.isfinite(b); ds[ok]=b[ok]
            W.update({q:(A[j] if k=='sm1' else np.nan_to_num(A[j])) for j,q in enumerate(v)})  # sm1: faltan del 11-9 al 7-12-2023; un hueco no es suelo seco
        return W
REL=ts._dem(); _ec={}
def alt_celda(c):
    if c not in _ec: _ec[c]=np.nanmean([ts._topo(REL,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)])
    return _ec[c]
_g={}
def puerta(sp):
    if sp not in _g: p=PR[sp]; r=float(p.get('off_season_factor') or 0); _g[sp]=np.array([r+(1-r)*su.compute_season_gate(max(d,1),p['season_windows']) for d in range(367)])
    return _g[sp]
def app_bol(B,doy,sp,temporada=True):  # fórmula de la app para boletus en un sitio neutro (B: lluvia de hace 0..45 días, suelo 5 d media y mínima, humedad, ET0)
    p=PR[sp]; f=FC[sp]/100; r=B[:,:46]; e=np.where(r>.2,np.maximum(r-1.2*f**1.3,0),0); w=np.exp(-.03*np.arange(26)); api=e[:,:26]@w; lo,hi=p.get('rain_pulse_lag_days',(8,22)); pulse=e[:,lo:hi+1].sum(1); wind=8*(.45+.85*.4)*(1-.55*f)
    et=np.clip(.55*(1-.6*f)+.012*wind,.15,1.8); sm=np.clip(B[:,48]+.0014*(api-35)-.028*(et-.7)*(B[:,49]/2.2),.05,.52); a,b=p.get('frost_soil_ramp',(2.5,6.)); sh_=np.clip((pulse-4)/20,0,1)*np.clip((B[:,47]-a)/max(b-a,.5),0,1)
    t=p['soil_temp_c']; T=tz(B[:,46],t['min'],t['opt_low'],t['opt_high'],t['max']); q=p['api_mm']; ap=tz(api,q['min'],q['opt_low'],q['opt_high'],q['max']); l,h=p['soil_moisture_opt']; ms=tz(sm,l*.55,l,h,min(h*1.45,.55))
    d=np.maximum(T,1e-6)**.34*np.maximum(ms,1e-6)**.26*np.maximum(ap,.12)**.18*np.maximum(.15+.85*sh_,1e-6)**.22; return np.where((T<=.02)|(ms<=.02),0,d)*(puerta(sp)[doy] if temporada else 1)
_L={}
def app_otras(B,T20,doy,sp):
    r=PR[sp]['fruiting_rule']
    if sp not in _L: _L[sp]=np.array([(su.season_curve(max(d,1),r['season_peaks'])+.01)**float(r['season_power']) for d in range(367)])
    mm=B[:,:int(r['rain_days'])].sum(1); ra=np.minimum(np.exp(r['rain_weight']*(np.sqrt(mm)-np.sqrt(r['rain_full_mm']))),1)*np.clip(mm/r['rain_min_mm'],0,1); te=np.exp(-(T20-r['temp_best_c'])**2/(2*r['temp_spread_c']**2)); fr=PR[sp].get('frost_soil_ramp'); g=np.clip((B[:,47]-(fr[0]-2))/2.5,0,1); return np.clip((_L[sp][doy]*ra*te-r['floor'])/(1-r['floor']),0,1)*g
RG=json.load(open(S+'nc/bol_regla.json')); MD=sh.load_model()
def curva(p,x):
    def b(m,a,c): w=(x-m+183)%366-183; return np.exp(-w**2/(2*np.where(w<0,abs(a)+5,abs(c)+5)**2))
    y=np.arange(1,367); F=lambda x_:(lambda b_:b_(*p[:3])+np.exp(min(p[6],1.5))*b_(*p[3:6]))(lambda m,a,c:(lambda w:np.exp(-w**2/(2*np.where(w<0,abs(a)+5,abs(c)+5)**2)))((x_-m+183)%366-183)); return np.log(F(x)/F(y).max()+.01)
def señales(per,W,i,dz,I,lat):
    """Tabla de una cita: fila por día pedido. W: tiempo de su celda"""
    P,T,TN,TX=W['P'][i],W['T'][i]+dz,W['TN'][i]+dz,W['TX'][i]+dz; soil=W['ST'][i]+dz; et=hv._hargreaves(T,TN,TX,lat,per.doy); J=I[:,None]-np.arange(46); so=soil[I[:,None]-np.arange(5)]; e7=et[I[:,None]-np.arange(7)].mean(1)
    return np.c_[P[J],so.mean(1),so.min(1),W['S1'][i][I],e7]

from com import *; import copy
from boletus_madrid.config import load_species_profiles; from boletus_madrid.model.suitability import smooth_trapezoid as tz,compute_season_gate,compute_dynamic_fruiting
PR=load_species_profiles(); FCC={'niscalo':55.,'cardo':5.}
def dyn(B,doy,p,sp,gate=True,partes=False,B2=None):
    """fórmula de la app en un sitio neutro, por filas. B: lluvia de hace 0..45 días, suelo 5 d media y mínima, humedad, ET0"""
    f=FCC[sp]/100; r=B[:,:46]; e=np.where(r>.2,np.maximum(r-1.2*f**1.3,0),0); w=np.exp(-.03*np.arange(26)); api=e[:,:26]@w; lo,hi=p.get('rain_pulse_lag_days',(8,22)); pulse=e[:,lo:hi+1].sum(1); wind=8*(.45+.85*.4)*(1-.55*f)
    et=np.clip(.55*(1-.6*f)+.012*wind,.15,1.8); sm=np.clip(B[:,48]+.0014*(api-35)-.028*(et-.7)*(B[:,49]/2.2),.05,.52)
    a,b=p.get('frost_soil_ramp',(2.5,6.)); sh_=np.clip((pulse-4)/20,0,1)*np.clip((B[:,47]-a)/max(b-a,.5),0,1)
    t=p['soil_temp_c']; ts=tz(B[:,46],t['min'],t['opt_low'],t['opt_high'],t['max']); q=p['api_mm']; ap=tz(api,q['min'],q['opt_low'],q['opt_high'],q['max']); l,h=p['soil_moisture_opt']; ms=tz(sm,l*.55,l,h,min(h*1.45,.55))
    d=np.maximum(ts,1e-6)**.34*np.maximum(ms,1e-6)**.26*np.maximum(ap,.12)**.18*np.maximum(.15+.85*sh_,1e-6)**.22; d=np.where((ts<=.02)|(ms<=.02),0,d)
    g=GATE(p)[doy] if gate and p.get('season_windows') else 1.
    return (d*g,dict(temp=ts,agua=ms,api=ap,choque=sh_,epoca=g*np.ones(len(d)))) if partes else d*g
_g={}
def GATE(p):
    k=json.dumps(p.get('season_windows')); 
    if k not in _g: _g[k]=np.array([compute_season_gate(max(d,1),p['season_windows']) for d in range(367)])
    return _g[k]
if __name__=='__main__':  # comprobación contra el código real
    from boletus_madrid.weather.open_meteo import DailyWeatherSeries as DW; from boletus_madrid.weather.downscale import downscale_microclimate as dm
    z=np.load('tabla.npz'); B=z['B']; g=np.random.default_rng(0); 
    for sp in('niscalo','cardo'):
        T={k:np.array([v]) for k,v in dict(dem=0.,twi=6.8,fcc_pct=FCC[sp],wind_exposure=.4,soil_sand_pct=60.,solar_mid_autumn=0.).items()}; d=0
        for i in g.integers(0,len(B),400):
            b=B[i].astype(float); soil=np.full(46,b[46]); soil[-1]=b[47]; soil[-5:-1]=(5*b[46]-b[47])/4; doy=int(DOY[z['i'][i]]); s=DW(dates=['2020-01-01']*46,precip_mm=b[:46][::-1],temp_2m_c=soil,soil_temp_c=soil,soil_moisture=np.full(46,b[48]),wind_kmh=np.full(46,8.),et0_mm=np.full(46,b[49]),ref_elevation_m=0.,source='x')
            r=float(compute_dynamic_fruiting(np.ones(1),dm(T,s,solar_stats=(0.,1.),profile=PR[sp]),PR[sp],doy=doy)['dynamic_fruiting'][0]); d=max(d,abs(r-dyn(B[i:i+1],np.array([doy]),PR[sp],sp)[0]))
        print(sp,'diferencia máxima con la app',round(d,5))

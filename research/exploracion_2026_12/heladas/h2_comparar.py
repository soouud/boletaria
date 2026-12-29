from rutas_heladas import RP, AEMET
from h1_previsiones_archivadas import *; from scipy.interpolate import CubicSpline; from boletus_madrid.weather.aemet import blend_station_days
O=dict(np.load('runs.npz')); M=dict(np.load(AEMET,allow_pickle=True)); ids={str(i):k for k,i in enumerate(M['id'])}; D0=date(2009,1,1)
C=json.load(open(str(RP)+'/config/orographic_calibration.json'))['zones']; OLD=json.load(open(str(RP)+'/data/validation/orographic_calibration_study.json'))['calibrated_params']; print({z:(OLD[z].get('tmin_offset_c'),OLD[z].get('rain_mult'),C[z]['tmin_offset_c'],C[z]['rain_mult']) for z in C})
HS={m:np.asarray(OmFileReader.from_fsspec(F,f'data/{m}/static/HSURF.om').read_array((slice(y0,y1),slice(x0,x1)))) for m in('ecmwf_ifs025','ecmwf_aifs025_single')}; ST={'ecmwf_ifs025':3,'ecmwf_aifs025_single':6}
N1=94 # horas
def horas(m,d,v,n):
    a=O.get(f'{m}|{d}|{v}') if f'{m}|{d}|{v}' in O else None
    if a is None: return None
    if m=='ecmwf_ifs025': t=np.r_[np.arange(0,145,3),np.arange(150,150+6*(a.shape[1]-49),6)]
    else: t=np.arange(a.shape[1])*6
    return t,a[n]
GT={}
for n,(z,c) in enumerate(Z.items()):
    el=float(c.ref_station['elev_m']); g=lambda s:{str(D0+timedelta(days=i)):{k:float(x) for k,x in(('temp_min_c',M['tmin'][ids[s],i]),('temp_2m_c',M['tmed'][ids[s],i]),('precip_mm',M['prec'][ids[s],i])) if np.isfinite(x)} for i in range((date(2026,10,1)-D0).days,(date(2026,12,20)-D0).days)}
    ss=[s for s in c.stations if str(s['idema']) in ids]; b=blend_station_days({str(s['idema']):g(str(s['idema'])) for s in ss},ss,lat=P[n][0],lon=P[n][1],ref_elev_m=el); r=str(c.ref_station['idema']); GT[z]=(el,b,g(r) if r in ids else {},len(ss))
R=[]
for n,z in enumerate(Z):
    el,bl,rf,ns=GT[z]
    for k in(5,6,7):
        for i in range(80):
            D=date(2026,10,1)+timedelta(days=i); d=D-timedelta(days=k); q={}
            for m in HS:
                a=horas(m,d,'temperature_2m',n); p=horas(m,d,'precipitation',n)
                if a is None or p is None: break
                off=1 if D>=date(2026,10,25) else 2; h=np.arange(24*k-off,24*k-off+24); tt=CubicSpline(a[0],a[1])(h)-.0065*(el-float(HS[m][IX[n][0]-y0,IX[n][1]-x0])); s=(p[0]>24*k-off)&(p[0]<=24*k-off+24); q[m]=(tt.min(),tt.mean(),float(np.maximum(np.nan_to_num(p[1][s]),0).sum()))
            if len(q)<2 or not np.isfinite([x for y in q.values() for x in y]).all(): continue
            a,b=q['ecmwf_ifs025'],q['ecmwf_aifs025_single']; ob=bl.get(str(D),{}); o2=rf.get(str(D),{}); R.append((n,k,.75*a[0]+.25*b[0],.6*a[1]+.4*b[1],.25*a[2]+.75*b[2],ob.get('temp_min_c',np.nan),ob.get('temp_2m_c',np.nan),ob.get('precip_mm',np.nan),o2.get('temp_min_c',np.nan),o2.get('precip_mm',np.nan),i))
R=np.array(R); np.save('pares.npy',R); print(len(R),'pares; estaciones por comarca',{z[:12]:GT[z][3] for z in GT}); zz=list(Z); n=R[:,0].astype(int)
to={'sin corrección':np.zeros(8),'antigua (la de la web)':np.array([OLD[z]['tmin_offset_c'] for z in zz]),'actual v2.2':np.array([C[z]['tmin_offset_c'] for z in zz])}; mu={'sin corrección':np.ones(8),'antigua (la de la web)':np.array([OLD[z]['rain_mult'] for z in zz]),'actual v2.2':np.array([C[z]['rain_mult'] for z in zz])}
def fr(pr,ob,ix=None):
    o=ob<=0; p=pr<=0; tp=(o&p).sum(); return round(100*tp/max(o.sum(),1)),round(100*tp/max(p.sum(),1)),int(o.sum())
rng=np.random.default_rng(1); dias=R[:,10].astype(int)
for nm,ot,op in(('mezcla de estaciones',5,7),('estación de referencia',8,9)):
    print('\nFrente a',nm)
    for c in to:
        v=np.isfinite(R[:,ot]); pr=R[v,2]+to[c][n[v]]; ob=R[v,ot]; a=fr(pr,ob); B=[]
        for _ in range(400): u=rng.integers(0,80,80); w=np.bincount(u,minlength=80)[dias[v]]; o=ob<=0; p=pr<=0; B.append((w*(o&p)).sum()/max((w*o).sum(),1)*100)
        w=np.isfinite(R[:,op]); print(f'  {c:24s} heladas detectadas {a[0]} % [{np.percentile(B,2.5):.0f}-{np.percentile(B,97.5):.0f}] (avisos acertados {a[1]} %, n={a[2]} de {v.sum()}) | error mín {np.abs(pr-ob).mean():.2f} °C sesgo {(pr-ob).mean():+.2f} | error lluvia {np.abs(R[w,4]*mu[c][n[w]]-R[w,op]).mean():.2f} mm')
print('\npor comarca (mezcla)'); 
for j,z in enumerate(zz):
    v=np.isfinite(R[:,5])&(n==j); print(' ',z[:18],int((R[v,5]<=0).sum()),{c:fr(R[v,2]+to[c][j],R[v,5])[:2] for c in to},'sesgo sin corregir',round(float((R[v,2]-R[v,5]).mean()),2))

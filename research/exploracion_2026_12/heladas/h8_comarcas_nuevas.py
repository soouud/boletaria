"""Corrección de la mínima para las comarcas añadidas el 31-12-2026, con el mismo método que h1-h3.

Usa runs.npz de h1_previsiones_archivadas.py ejecutado solo con esas comarcas (allí, Z = las dos nuevas).
Resultado, en bloques de 10 días no vistos: heladas detectadas, de 15 a 42 % (Cantalojas) y de 18 a 50 % (Burgos).
El 1-1-2027 se repitió con Cameros y Navarra: Cameros, +0,05 °C; Ultzama, −0,32; Erro, −0,39 (solo 3 y 27 heladas: no se aplican). Burgos volvió a dar −1,91.
El 2-1-2027, con Albarracín (y Cameros para comprobar: otra vez +0,05): −1,51 °C; 57 heladas, detectadas de 11 a 39 %.
"""
from rutas_heladas import RP, AEMET
from h1_previsiones_archivadas import *; from scipy.interpolate import CubicSpline; from boletus_madrid.weather.aemet import blend_station_days
O=dict(np.load('runs.npz')); M=dict(np.load(AEMET,allow_pickle=True)); ids={str(i):k for k,i in enumerate(M['id'])}; D0=date(2009,1,1)
C=json.load(open(str(RP)+'/config/orographic_calibration.json'))['zones']; OLD=json.load(open(str(RP)+'/data/validation/orographic_calibration_study.json'))['calibrated_params']; 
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
import sys
pr,ob,dia=R[:,2],R[:,5],R[:,10].astype(int); ok=np.isfinite(ob); B=dia//10
def ev(p,s): o=ob[s]<=0; q=p[s]<=0; return f'heladas {int(o.sum())}, detectadas {100*(o&q).sum()/max(o.sum(),1):.0f} %, avisos buenos {100*(o&q).sum()/max(q.sum(),1):.0f} %, error {np.abs(p[s]-ob[s]).mean():.2f}, sesgo {(p[s]-ob[s]).mean():+.2f}'
def aj(s): m=len(np.unique(dia[s])); return m*np.median((ob-pr)[s])/(m+20)
for j,z in enumerate(zz):
    v=ok&(n==j); p=pr.copy()
    for a in(0,1): s=v&(B%2==a); t=v&(B%2!=a); p[s]=pr[s]+aj(t)
    print(z,'noches',len(np.unique(dia[v])),'| sin corregir:',ev(pr,v)); print('   corregido, en días no vistos:',ev(p,v)); print('   valor final',round(float(aj(v)),2))

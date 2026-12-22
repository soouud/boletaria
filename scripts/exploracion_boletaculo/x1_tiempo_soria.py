# Tiempo ERA5 de las dos comarcas sorianas, 1994-2022
import rutas
import p3_tiempo as reg,numpy as np,time,sys; from datetime import date; from concurrent.futures import ProcessPoolExecutor
FIN,NOMBRE=(2025,'soria94_24.npz') if 'version2' in sys.argv else (2023,'soria94.npz')
V={'p':'precipitation','t':'temperature_2m','st':'soil_temperature_0_to_7cm','sm':'soil_moisture_0_to_7cm'}; CE=[(41.82,-2.88),(41.9825,-2.82)]; IX=[(int(round((a-36)/.25)),int(round((b+10)/.25))) for a,b in CE]
def f(j):
    k,p,h=j
    try: a=reg.lee(p)
    except Exception as e: return k,h,str(e)[:80]
    return k,h,np.stack([a[i,q] for i,q in IX])
if __name__=='__main__':
    t=time.time(); J=[]
    for k,v in V.items():
        n=f'data/copernicus_era5/{v}'; J+=[(k,f'{n}/year_{y}.om',reg.H(y)) for y in range(1994,2022)]+[(k,f'{n}/chunk_{c}.om',c*504) for c in range(reg.H(2022)//504,reg.H(FIN)//504+1)]
    H0=reg.H(1994); N=reg.H(FIN)-H0; A={k:np.full((2,N),np.nan,np.float32) for k in V}; bad=[]
    with ProcessPoolExecutor(8) as ex:
        for k,h,a in ex.map(f,J):
            if isinstance(a,str): bad.append(a); continue
            s=h-H0; i,e=max(0,-s),min(a.shape[1],N-s)
            if e>i: b=a[:,i:e]; d=A[k][:,s+i:s+e]; ok=np.isfinite(b); d[ok]=b[ok]
    d={k:v.reshape(2,-1,24) for k,v in A.items()}; np.savez(NOMBRE,p=d['p'].sum(2),t=d['t'].mean(2),tn=d['t'].min(2),tx=d['t'].max(2),st=d['st'].mean(2),sm=d['sm'].mean(2)); print('hecho',{k:round(float(np.isnan(v).mean()),4) for k,v in A.items()},bad[:2],round(time.time()-t))

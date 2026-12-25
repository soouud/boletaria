# ERA5 0,25° diario de 2009-2026 para la región 36-47N, 10O-18E: un proceso por variable y tramo
import sys,time; import rutas
import numpy as np, run_honest_validation as hv
from omfiles import OmFileReader
from datetime import datetime,timezone
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor
import requests
V={'p':('precipitation','sum'),'t':('temperature_2m','mmm'),'td':('dew_point_2m','mean'),'sm1':('soil_moisture_0_to_7cm','mean'),'sm2':('soil_moisture_7_to_28cm','mean'),'sm3':('soil_moisture_28_to_100cm','mean'),'st2':('soil_temperature_7_to_28cm','mean'),'rad':('shortwave_radiation','mean'),'sn':('snowfall_water_equivalent','sum')}
Y=slice(int((36+90)/.25),int((47+90)/.25)+1); X=slice(int((-10+180)/.25),int((18+180)/.25)+1)
H=lambda y:int(datetime(y,1,1,tzinfo=timezone.utc).timestamp()//3600)
import threading
class Blo:
    B=1<<18
    def __init__(s): s.f=hv._S3Range(); s.c={}; s.l=threading.Lock(); s.k={}; s.z={}
    def size(s,p):
        if p not in s.z: s.z[p]=s.f.size(p)
        return s.z[p]
    def bl(s,p,i):
        with s.l: lk=s.k.setdefault(i,threading.Lock())
        with lk:
            if i not in s.c: s.c[i]=s.f.cat_file(p,i*s.B,min((i+1)*s.B,s.size(p)))
        return s.c[i]
    def cat_file(s,path,start=None,end=None,**_):
        a,b=start//s.B,(end-1)//s.B; d=b''.join(s.bl(path,i) for i in range(a,b+1)); return d[start-a*s.B:end-a*s.B]
def lee(path):
    f=Blo(); a=requests.adapters.HTTPAdapter(pool_maxsize=40); f.f.s.mount('https://',a); n=OmFileReader.from_fsspec(f,path).shape[2]
    ys=list(range(Y.start,Y.stop,2))
    def fila(y): return np.asarray(OmFileReader.from_fsspec(f,path).read_array((slice(y,min(y+2,Y.stop)),X,slice(0,n))),np.float32)
    with ThreadPoolExecutor(24) as ex: return np.concatenate(list(ex.map(fila,ys)))
def run(j):
    import os
    if os.path.exists(f'era/{j[0]}_{j[2]//24}.npy'): return j[0],j[2],()

    k,path,h0=j
    try:
        a=lee(path)
    except Exception as e: return k,h0,str(e)[:100]
    n=a.shape[2]//24; a=a[:,:,:n*24].reshape(*a.shape[:2],n,24); 
    if V[k][1]=='sum': o=[a.sum(3)]
    elif V[k][1]=='mean': o=[a.mean(3)]
    else: o=[a.mean(3),a.min(3),a.max(3)]
    np.save(f'era/{k}_{h0//24}.npy',np.stack(o).astype(np.float32)); return k,h0,a.shape
if __name__=='__main__':
    t=time.time(); J=[]
    for k,(v,_) in V.items():
        J+=[(k,f'data/copernicus_era5/{v}/year_{y}.om',H(y)) for y in range(2009,hv.LAST_YEAR_FILE+1)]
        a,b=H(hv.LAST_YEAR_FILE+1)//hv.CHUNK_H,int(time.time()//3600)//hv.CHUNK_H; J+=[(k,f'data/copernicus_era5/{v}/chunk_{c}.om',c*hv.CHUNK_H) for c in range(a,b+1)]
    print(len(J),'ficheros',flush=True)
    with ProcessPoolExecutor(6) as ex:
        for i,r in enumerate(ex.map(run,J)):
            if isinstance(r[2],str) or i%40==0: print(i,r,round(time.time()-t),flush=True)
    print('hecho',round(time.time()-t))

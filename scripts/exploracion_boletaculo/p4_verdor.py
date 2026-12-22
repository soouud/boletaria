import rutas
import requests,re,h5py,fsspec,time,numpy as np
from concurrent.futures import ProcessPoolExecutor
S='https://noaa-cdr-ndvi-pds.s3.amazonaws.com/'
def lst(y):
    r=requests.get(S,params={'list-type':2,'prefix':f'data/{y}/','max-keys':1000},timeout=60).text; return [k for k in re.findall(r'<Key>([^<]*)',r) if '13C1' in k]
def one(k):
    d=re.search(r'_(\d{8})_c',k).group(1)
    for _ in range(3):
        try:
            h=h5py.File(fsspec.open(S+k,block_size=1<<20).open()); a=h['NDVI'][0,860:1080,3400:3960]; q=h['QA'][0,860:1080,3400:3960]; return d,'VIIRS' in k,a,q
        except Exception as e: err=e
    print('falta',k,str(err)[:60]); return None
if __name__=='__main__':
    t=time.time(); K=[]
    for y in range(2009,2027): K+=lst(y)[::5]
    print(len(K),flush=True)
    with ProcessPoolExecutor(8) as ex: R=[r for r in ex.map(one,K,chunksize=4) if r]
    np.savez_compressed('ndvi.npz',d=np.array([r[0] for r in R]),v=np.array([r[1] for r in R]),a=np.stack([r[2] for r in R]),q=np.stack([r[3] for r in R])); print('hecho',len(R),round(time.time()-t))

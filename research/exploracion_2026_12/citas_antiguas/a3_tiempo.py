"""Tiempo de ERA5, 1974-2009, en las celdas con citas antiguas"""
from com2 import *; import time; from concurrent.futures import ProcessPoolExecutor
import examine_blind_morel as ex
V={'p':'precipitation','t':'temperature_2m','st2':'soil_temperature_7_to_28cm','sm1':'soil_moisture_0_to_7cm'}
def f(a):
    (k,y),CE=a; o=f'era/{k}_{y}.npy'
    if os.path.exists(o): return k,y,0
    r=ex._read_job(((k,0,f'data/copernicus_era5/{V[k]}/year_{y}.om'),[(36+c[0]*.25,-10+c[1]*.25) for c in CE]))[1]
    if isinstance(r,str): return k,y,r
    n=r.shape[1]//24; h=r[:,:n*24].reshape(len(CE),n,24); np.save(o,np.stack([h.sum(2)] if k=='p' else [h.mean(2),h.min(2),h.max(2)] if k=='t' else [h.mean(2)]).astype(np.float32)); return k,y,n
if __name__=='__main__':
    R=[r for r in json.load(open('citas.json')) if '1975'<=r['iso'][:4]]; CE=sorted({gc(r['lat'],r['lon']) for r in R}); os.makedirs('era',exist_ok=True); json.dump(CE,open('era/celdas.json','w'))
    with ProcessPoolExecutor(6) as pool:
        for r in pool.map(f,[((k,y),CE) for y in range(1974,2010) for k in V]): print(*r,flush=True)

import rutas
import json,math,os,urllib.request
from concurrent.futures import ThreadPoolExecutor
T=sorted({(math.floor(r['lat']),math.floor(r['lon'])) for r in json.load(open('citas.json'))})
def f(t):
    la,lo=t; n=f"Copernicus_DSM_COG_30_{'N' if la>=0 else 'S'}{abs(la):02d}_00_{'E' if lo>=0 else 'W'}{abs(lo):03d}_00_DEM"; o=f'dem/{la}_{lo}.tif'
    if not os.path.exists(o):
        try: d=urllib.request.urlopen(f'https://copernicus-dem-90m.s3.amazonaws.com/{n}/{n}.tif',timeout=60).read(); open(o,'wb').write(d)
        except Exception as e: return (t,str(e)[:40])
with ThreadPoolExecutor(12) as ex: print(len(T),[x for x in ex.map(f,T) if x])

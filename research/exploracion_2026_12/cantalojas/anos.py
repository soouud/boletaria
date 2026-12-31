"""Nivel del modelo congelado para edulis en la comarca, año a año (2010-2026), con el tiempo de ERA5.

2026 no se usó para nada antes. Uso: desde la raíz, con PYTHONPATH=src:scripts.
"""
import os; os.environ['BOLETARIA_TRIAL_ZONES']='1'
import sys; sys.path.insert(0,'scripts'); sys.argv=['x']
import numpy as np
from datetime import date,timedelta
import run_external_validation as ext
from boletus_madrid.config import DATA_DIR,load_zones_config,load_species_profiles
from boletus_madrid.model import shadow as sh, when_blend as wb
z='cantalojas_galve'; ext.ERA5=DATA_DIR/'weather_cache'/'climate_era5.npz'
d=np.load(ext.ERA5); print(list(d['cells'])[:12]); s=ext.load_cells([(41.2,-3.2)])[(41.2,-3.2)]; ok,s=s; D=list(s.dates); print('serie',D[0],D[-1],'último día con dato',D[int(np.flatnonzero(ok).max())])
P=load_species_profiles()
def rain(y,a,b): return sum(float(s.precip_mm[i]) for i,x in enumerate(D) if f'{y}-{a}'<=x<=f'{y}-{b}' and ok[i])
T=[(m,k) for m,k in((9,20),(10,1),(10,10),(10,20),(10,31),(11,10),(11,20))]
print('año  lluvia 1sep-31oct, 1-15nov |', ' '.join(f'{k}/{m}' for m,k in T),'| edulis: nivel del modelo congelado (0-100)')
for y in range(2010,2027):
    r=sh.predict_zone(z,s,[f'{y}-{m:02d}-{k:02d}' for m,k in T],('edulis',)).get('edulis',[]); v={x['date']:wb.level_from_score('edulis',x['score']) for x in r}
    print(y,'%4.0f %4.0f |'%(rain(y,'09-01','10-31'),rain(y,'11-01','11-15')),' '.join('%4.0f'%(100*v[t]) if (t:=f'{y}-{m:02d}-{k:02d}') in v else '   -' for m,k in T),'| media %.0f'%(100*np.mean(list(v.values()))) if v else '')

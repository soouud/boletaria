"""Los datos van en data/raw/exploracion/expansion, fuera del repositorio."""
import os
from pathlib import Path
RP = Path(__file__).resolve().parents[3]
(RP / "data/raw/exploracion/expansion").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/expansion")
import json,sys,numpy as np
sys.path.insert(0,str(RP/'src')); from boletus_madrid.geo.crs import wgs84_to_utm30n
from rasterio.features import rasterize; from rasterio.transform import from_origin
F=json.load(open(str(RP)+'/data/raw/legal_oficial/cyl_cotos.json'))['features']; C=json.load(open('comarcas.json'))
for n in ('*Urbión','*Pinar Grande','*Segovia','*Gredos-Tiemblo','Pinares de Burgos','Demanda burgalesa','Montaña Palentina','Sanabria','Aliste-Culebra','Sierra de Francia','El Rebollar','Bierzo-Ancares','Riaza-Ayllón','Tierra de Pinares','Almazán','Moncayo','Gredos norte','Tiétar'):
    r=C[n]; x,y=wgs84_to_utm30n(np.array([r['lon']]),np.array([r['lat']])); x,y=float(x[0]),float(y[0]); H=14000; t=from_origin(x-H,y+H,200,200)
    m=rasterize([(f['geometry'],i+1) for i,f in enumerate(F) if f.get('geometry')],out_shape=(140,140),transform=t,fill=0,dtype='int32'); k=np.unique(m[m>0]); r['coto_pct']=round(100*float((m>0).mean())); r['cotos']=[F[i-1]['properties'].get('c_clave_id') for i in k]
    print(f"{n:20s} coto {r['coto_pct']:3d} % acotados {len(k)} {r['cotos'][:5]}")
json.dump(C,open('comarcas.json','w'),ensure_ascii=False,indent=1)

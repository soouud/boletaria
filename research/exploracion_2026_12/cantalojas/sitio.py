"""¿Caen las citas en buen sitio? Puesto de cada cita frente a todo el bosque y al bosque igual de accesible (0,5 = azar), con el mismo margen de error.

citas.json: citas de GBIF de Ayllón (no se guardan aquí: muchas no permiten uso comercial y solo sirven para examinar).
"""
import os,json; os.environ['BOLETARIA_TRIAL_ZONES']='1'
import numpy as np; from scipy.ndimage import maximum_filter
from boletus_madrid.config import load_zones_config,DATA_DIR; from boletus_madrid.model.engine import BoletusEngine; from boletus_madrid.geo.crs import wgs84_to_utm30n
z='cantalojas_galve'; e=BoletusEngine(pilot_dir=DATA_DIR/'zones'/z,cfg=load_zones_config()[z]); S=e.static; g=e.grid
from boletus_madrid.geo.io import load_raster_stack
_,U=load_raster_stack(DATA_DIR/'zones'/z,fires=False)  # las citas son de antes del incendio
C=[c for c in json.load(open('citas.json')) if -3.30<=c['lon']<=-3.05 and 41.14<=c['lat']<=41.27]
key={'edulis':'edulis','pinophilus':'pinophilus','reticulatus':'reticulatus','aereus':'aereus','niscalo':'niscalo','cardo':'cardo'}
print({c['g'] for c in C}); rng=np.random.default_rng(0); R=[]; day={'edulis':'2027-10-25','pinophilus':'2027-10-25','reticulatus':'2027-09-20','niscalo':'2027-11-15','cardo':'2027-11-15'}
M={}
for c in C:
    s=c['g']; 
    if s not in M: M[s]=e.evaluate(species=s,target_date=day[s],scenario='climatology',use_live_weather=False)['final_suitability']
    x,y=wgs84_to_utm30n(c['lon'],c['lat']); r,q=(int(round(float(v))) for v in g.xy_to_rowcol(x,y))
    if not(0<=r<g.height and 0<=q<g.width): continue
    u=c['unc'] or 250; k=max(0,int(round(min(u,1000)/50))); m=maximum_filter(M[s],2*k+1) if k else M[s]
    base=(U['open_habitat_id']>0) if s=='cardo' else (U['host_id']>.5); w=S['walk_min']; near=base&(np.abs(w-w[r,q])<=10)
    a=m[base]; b=m[near] if near.sum()>200 else a; f=lambda A:float((A<m[r,q]).mean()+.5*(A==m[r,q]).mean())
    R.append((s,c['iso'],u,(r//10,q//10),round(100*float(m[r,q])),round(f(a),2),round(f(b),2),int(w[r,q]),int(U['host_id'][r,q]),round(float(U['soil_ph'][r,q]),2),int(S.get('fire_year',np.zeros_like(w))[r,q]>0)))
for x in sorted(R,key=str): print(*x)
for n,ok in(('todas',lambda x:1),('boletus',lambda x:x[0] in('edulis','pinophilus','reticulatus')),('<=250 m',lambda x:x[2]<=250)):
    v={}; [v.setdefault((x[0],x[3]),[]).append(x[5:7]) for x in R if ok(x)]; v=np.array([np.mean(t,0) for t in v.values()]); print(n,'sitios distintos',len(v),'puesto medio frente al bosque / igual de accesible',v.mean(0).round(2))

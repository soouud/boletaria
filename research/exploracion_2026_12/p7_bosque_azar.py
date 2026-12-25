import rutas
import json,urllib.request,urllib.parse,time,random
from concurrent.futures import ThreadPoolExecutor
import numpy as np
d=json.load(open('donde.json')); T=d['T']
rng=np.random.default_rng(5); C=[]
for t in T:
    t['azar']=[]
    for _ in range(4):
        q=rng.uniform(1,25); a=rng.uniform(0,2*np.pi); t['azar'].append(len(C)); C.append(dict(lat=t['lat']+q*np.cos(a)/111.2,lon=t['lon']+q*np.sin(a)/111.2/np.cos(np.radians(t['lat']))))
B='https://iepnb.gob.es/geoserver/foto_fija_mfe/ows?'; KEEP=['descr_forarb','nm_fccarb','id_sp1','nom_sp1','nm_o1','id_e1','nom_e1','id_sp2','nom_sp2','nm_o2','id_e2','nm_hmmat','nm_fccher','nb_format','nb_tipestr','nb_regbio','descr_uso_pda']
def q(r):
    p=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='foto_fija_mfe:foto_fija_avance_form_arbolada',outputFormat='application/json',count=1,propertyName=','.join(KEEP),CQL_FILTER=f"INTERSECTS(geom,SRID=4326;POINT({r['lon']} {r['lat']}))")
    for k in range(3):
        try: f=json.loads(urllib.request.urlopen(B+urllib.parse.urlencode(p),timeout=60).read())['features']; r['mfe']={k:f[0]['properties'][k] for k in KEEP} if f else {}; return 1
        except Exception as e: err=e; time.sleep(1)
    r['mfe']=None; return 0
A=C; t0=time.time(); print(len(A),'consultas',flush=True); n=0
with ThreadPoolExecutor(5) as ex:
    for i,o in enumerate(ex.map(q,A)):
        n+=o
        if i%500==0: print(i,n,round(time.time()-t0),flush=True)
json.dump(dict(azar=[t['azar'] for t in T],C=C),open('azar.json','w')); print('hecho',n,'de',len(A),round(time.time()-t0))

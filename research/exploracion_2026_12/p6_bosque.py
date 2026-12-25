import rutas
import json,urllib.request,urllib.parse,time,random
from concurrent.futures import ThreadPoolExecutor
import numpy as np
R=[r for r in json.load(open('citas.json')) if r['c']=='ES' and r['unc'] is not None and r['unc']<=250]
T=[r for r in R if r['g'].startswith('Boletus ')]; H=[r for r in R if not r['g'].startswith('Boletus ') and r['sp'] not in('Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus')]
xy=lambda L:np.array([[r['lat'],r['lon']*np.cos(np.radians(r['lat']))] for r in L])*111.2
a,b=xy(T),xy(H); near=np.zeros(len(H),int)
rng=random.Random(3); pick=set()
for i in range(len(T)):
    d=np.hypot(*(b-a[i]).T); j=np.where((d<=25)&(d>.5))[0].tolist(); rng.shuffle(j); T[i]['ctrl']=j[:30]; pick|=set(j[:12])
print(len(T),'citas;',len(H),'ayuda;',len(pick),'controles a consultar; sin controles',sum(len(t['ctrl'])<5 for t in T),flush=True)
for t in T: t['ctrl']=[j for j in t['ctrl'] if j in pick]
pick=sorted(pick); m={j:k for k,j in enumerate(pick)}; C=[H[j] for j in pick]
for t in T: t['ctrl']=[m[j] for j in t['ctrl']]
B='https://iepnb.gob.es/geoserver/foto_fija_mfe/ows?'; KEEP=['descr_forarb','nm_fccarb','id_sp1','nom_sp1','nm_o1','id_e1','nom_e1','id_sp2','nom_sp2','nm_o2','id_e2','nm_hmmat','nm_fccher','nb_format','nb_tipestr','nb_regbio','descr_uso_pda']
def q(r):
    p=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='foto_fija_mfe:foto_fija_avance_form_arbolada',outputFormat='application/json',count=1,propertyName=','.join(KEEP),CQL_FILTER=f"INTERSECTS(geom,SRID=4326;POINT({r['lon']} {r['lat']}))")
    for k in range(3):
        try: f=json.loads(urllib.request.urlopen(B+urllib.parse.urlencode(p),timeout=60).read())['features']; r['mfe']={k:f[0]['properties'][k] for k in KEEP} if f else {}; return 1
        except Exception as e: err=e; time.sleep(1)
    r['mfe']=None; return 0
A=T+C; t0=time.time(); print(len(A),'consultas',flush=True); n=0
with ThreadPoolExecutor(5) as ex:
    for i,o in enumerate(ex.map(q,A)):
        n+=o
        if i%500==0: print(i,n,round(time.time()-t0),flush=True)
json.dump(dict(T=T,C=C),open('donde.json','w')); print('hecho',n,'de',len(A),round(time.time()-t0))

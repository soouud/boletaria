from com import *; import urllib.request,urllib.parse,time
from concurrent.futures import ThreadPoolExecutor
os.chdir(S+'nc'); g=np.random.default_rng(4)
R=[r for r in json.load(open('citas_setas.json')) if r['c']=='ES' and (r['unc'] or 1e9)<=250]; T=[]; seen=set()
for r in R:
    k=(r['g'],round(r['lat'],3),round(r['lon'],3))
    if k not in seen: seen.add(k); T.append(r)
Z=[]
for i,t in enumerate(T):  # puntos al azar a 1-25 km
    for _ in range(4 if t['g']=='niscalo' else 8):
        q=g.uniform(1,25); a=g.uniform(0,2*np.pi); Z.append(dict(g='azar',de=i,lat=t['lat']+q*np.cos(a)/111.2,lon=t['lon']+q*np.sin(a)/111.2/np.cos(np.radians(t['lat']))))
B='https://iepnb.gob.es/geoserver/foto_fija_mfe/ows?'; K1=['descr_forarb','nm_fccarb','id_sp1','nom_sp1','nm_o1','id_e1','nom_e1','nom_sp2','nm_o2','nm_hmmat','nm_fccher','nb_format']; K2=['id_claifn','nb_claifin','nb_tipestr','descr_clamfe','nb_forher','nb_format','nm_fccarb']
def one(r,ly,K):
    p=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='foto_fija_mfe:'+ly,outputFormat='application/json',count=1,propertyName=','.join(K),CQL_FILTER=f"INTERSECTS(geom,SRID=4326;POINT({r['lon']} {r['lat']}))")
    for k in range(3):
        try: f=json.loads(urllib.request.urlopen(B+urllib.parse.urlencode(p),timeout=60).read())['features']; return {k:f[0]['properties'].get(k) for k in K} if f else {}
        except Exception as e: time.sleep(1)
    return None
A=T+Z; t0=time.time(); esp=['niscalo' if r.get('g')!='azar' and r['g']=='niscalo' or r['g']=='azar' and T[r['de']]['g']=='niscalo' else 'cardo' for r in A]
def f(j):
    r,e=j
    if e=='niscalo': r['mfe']=one(r,'foto_fija_avance_form_arbolada',K1)
    else: r['uso']=one(r,'ff_uso',K2)
print(len(T),len(Z),flush=True)
with ThreadPoolExecutor(6) as ex:
    for i,_ in enumerate(ex.map(f,zip(A,esp))):
        if i%400==0: print(i,round(time.time()-t0),flush=True); json.dump(dict(T=T,Z=Z),open('sitios.json','w'))
json.dump(dict(T=T,Z=Z),open('sitios.json','w')); print('hecho',round(time.time()-t0))

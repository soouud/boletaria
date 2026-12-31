from com import *; import urllib.request,urllib.parse,time,collections; from concurrent.futures import ThreadPoolExecutor
import train_shadow_model as ts; os.chdir(S+'reb')
B='https://iepnb.gob.es/geoserver/foto_fija_mfe/ows?'; K=['nm_fccarb','nom_sp1','nm_o1','nom_e1','nom_sp2']
def one(r):
    p=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='foto_fija_mfe:foto_fija_avance_form_arbolada',outputFormat='application/json',count=1,propertyName=','.join(K),CQL_FILTER=f"INTERSECTS(geom,SRID=4326;POINT({r['lon']} {r['lat']}))")
    for k in range(3):
        try: f=json.loads(urllib.request.urlopen(B+urllib.parse.urlencode(p),timeout=25).read())['features']; return {k:f[0]['properties'].get(k) for k in K} if f else {}
        except Exception: time.sleep(1)
    return None
M=[m for m in json.load(open('meta.json')) if m['centro'] and (m['unc'] or 1e9)<=250]
with ThreadPoolExecutor(6) as ex:
    for m,v in zip(M,ex.map(one,M)): m['mfe']=v
json.dump(M,open('sitios.json','w'))
for m in M: print(m['iso'],m['sp'].split()[1][:8],round(m['alt'] or 0),'m',(m['mfe'] or {}).get('nom_sp1'),'|',(m['mfe'] or {}).get('nom_sp2'),(m['mfe'] or {}).get('nm_fccarb'),'fallo' if m['mfe'] is None else '')
C=[c for c in json.load(open(S+'bol2/donde.json'))['C'] if c.get('mfe')]; la=np.array([c['lat'] for c in C]); lo=np.array([c['lon'] for c in C]); near=np.zeros(len(C),bool)
for m in M: near|=np.hypot((la-m['lat'])*111.2,(lo-m['lon'])*84)<25
f=lambda L:collections.Counter((x['mfe'] or {}).get('nom_sp1') for x in L).most_common(8)
print('\nrebozuelo',len(M),f(M)); print('otras setas a <25 km',near.sum(),f([c for c,k in zip(C,near) if k]))
qp=lambda x:'Quercus pyrenaica' in (str((x['mfe'] or {}).get('nom_sp1')),str((x['mfe'] or {}).get('nom_sp2'))); quer=lambda x:'Quercus' in str((x['mfe'] or {}).get('nom_sp1'))
print('melojo rebozuelo',np.mean([qp(m) for m in M]).round(2),'otras',np.mean([qp(c) for c,k in zip(C,near) if k]).round(2),'| cualquier Quercus',np.mean([quer(m) for m in M]).round(2),np.mean([quer(c) for c,k in zip(C,near) if k]).round(2))

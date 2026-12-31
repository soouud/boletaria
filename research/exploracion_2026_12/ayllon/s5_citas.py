"""Citas de GBIF y cuántas caen fuera de las comarcas que ya tenemos."""
import os,sys; from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; sys.path[:0]=[RP+'src']; os.makedirs(RP+'data/raw/exploracion/ayllon/fich',exist_ok=True); os.chdir(RP+'data/raw/exploracion/ayllon')
import json,math
from concurrent.futures import ThreadPoolExecutor
import json,urllib.request,urllib.parse,collections,numpy as np
G='https://api.gbif.org/v1/occurrence/search?'
def get(**q): return json.load(urllib.request.urlopen(G+urllib.parse.urlencode(q,doseq=True),timeout=60))
K=dict(edulis=5954958,pinophilus=5954949,aereus=8733688,reticulatus=5954691,niscalo=[5248629,5248648,5462971,5248728,5248649],cardo=9075265); R=[]
for g,k in K.items():
    o=0
    while True:
        r=get(taxonKey=k,country='ES',decimalLatitude='41.02,41.42',decimalLongitude='-3.70,-3.00',hasCoordinate='true',limit=300,offset=o); R+=[dict(g=g,lat=x['decimalLatitude'],lon=x['decimalLongitude'],unc=x.get('coordinateUncertaintyInMeters'),y=x.get('year'),iso=str(x.get('eventDate',''))[:10],loc=str(x.get('locality') or x.get('verbatimLocality') or '')[:50],mun=x.get('municipality'),lic=x['license'][-30:]) for x in r['results']]; o+=300
        if r['endOfRecords']: break
json.dump(R,open('citas.json','w')); print(len(R),collections.Counter(r['g'] for r in R))
P=[r for r in R if (r['unc'] or 1e9)<=2000]; H,yb,xb=np.histogram2d([r['lat'] for r in P],[r['lon'] for r in P],bins=[np.arange(41.02,41.43,.04),np.arange(-3.70,-2.99,.05)]); print('precisas',len(P)); print('lon   ',' '.join(f'{x:5.2f}' for x in xb[:-1]))
for i in range(len(H)-1,-1,-1): print(f'{yb[i]:.2f} ',' '.join(f'{int(v):5d}' for v in H[i]))
print(collections.Counter(r['mun'] or r['loc'] for r in R).most_common(12))


import json,collections,yaml; from shapely.geometry import shape,Point,box
R=json.load(open('citas.json')); Z=yaml.safe_load(open(RP+'config/madrid_zones.yaml'))['zones']; it=Z.items() if isinstance(Z,dict) else [(z.get('id') or z.get('zone_id'),z) for z in Z]
b=dict(it)['sierra_rincon']['bbox_wgs84']; print('Rincón',b); M=shape(json.load(open(RP+'data/raw/forest_oficial/madrid_municipios.json'))['features'][0]['geometry']) if 0 else None
d=json.load(open(RP+'data/raw/forest_oficial/madrid_municipios.json')); c=d['features'][0]['geometry']['coordinates']; 
while isinstance(c[0],list): c=c[0]
print('coordenadas municipios',c[:2]); from shapely.ops import unary_union; import numpy as np,sys; from boletus_madrid.geo.crs import wgs84_to_utm30n
mad=unary_union([shape(f['geometry']).buffer(0) for f in d['features']]); utm=abs(c[0])>400
def enmad(r):
    if utm: x,y=wgs84_to_utm30n(np.array([r['lon']]),np.array([r['lat']])); return mad.contains(Point(float(x[0]),float(y[0])))
    return mad.contains(Point(r['lon'],r['lat']))
for nm,(la,lo) in {'Guadalajara (41.2,-3.27)':(41.2,-3.27),'Riaza (41.24,-3.47)':(41.24,-3.47)}.items():
    q=[r for r in R if abs(r['lat']-la)<=.18 and abs(r['lon']-lo)<=.24 and (r['y'] or 0)>=2010 and r['g']!='cardo']; n=[r for r in q if not enmad(r)]; bo=lambda L:sum(r['g']!='niscalo' for r in L); print(nm,'total',len(q),'boletus',bo(q),'| fuera de Madrid',len(n),'boletus',bo(n))
N=[r for r in R if not enmad(r) and 41.1<=r['lat']<=41.36 and -3.62<=r['lon']<=-3.05]; print('fuera de Madrid en toda la zona',len(N),collections.Counter(r['g'] for r in N),'desde 2010',sum((r['y'] or 0)>=2010 for r in N),'con <=250 m',sum((r['unc'] or 1e9)<=250 for r in N))
print(collections.Counter((round(r['lat'],1),round(r['lon'],1)) for r in N).most_common(10)); print(collections.Counter(r['iso'][5:7] for r in N))


C=json.load(open(RP+'data/raw/exploracion/expansion/comarcas.json')); Bx=[z['bbox_wgs84'] for _,z in it]; dentro=lambda r:enmad(r) or any(b['min_lat']<=r['lat']<=b['max_lat'] and b['min_lon']<=r['lon']<=b['max_lon'] for b in Bx)
G='https://api.gbif.org/v1/occurrence/search?'; BO=[5954958,5954949,8733688,5954691]; NI=[5249628] and [5248629,5248648]
def f(n):
    la,lo=C[n]['lat'],C[n]['lon']; do=.18/math.cos(math.radians(la)); o={}
    for k,t in(('bol',BO),('nis',NI)):
        R=[];off=0
        while True:
            r=json.load(urllib.request.urlopen(G+urllib.parse.urlencode(dict(taxonKey=t,country='ES',year='2010,2026',decimalLatitude=f'{la-.18:.3f},{la+.18:.3f}',decimalLongitude=f'{lo-do:.3f},{lo+do:.3f}',hasGeospatialIssue='false',limit=300,offset=off),doseq=True),timeout=60)); R+=r['results']; off+=300
            if r['endOfRecords']: break
        q=[dict(lat=x['decimalLatitude'],lon=x['decimalLongitude']) for x in R]; o[k]=(len(q),sum(not dentro(x) for x in q))
    return n,o
N=['Riaza-Ayllón','Sierra Norte Guadalajara','Gredos norte','Tiétar','Pinares de Burgos','Demanda burgalesa','Cameros','Moncayo','Almazán','Tierra de Pinares','Albarracín','Ezcaray','Alto Tajo']
with ThreadPoolExecutor(5) as ex: R=dict(ex.map(f,N))
for n in N: print(f"{n:26s} boletus {R[n]['bol'][0]:3d} -> nuevas {R[n]['bol'][1]:3d} | níscalo {R[n]['nis'][0]:3d} -> {R[n]['nis'][1]:3d}")
json.dump(R,open('nuevas.json','w'),ensure_ascii=False)

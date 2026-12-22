import rutas
import json,urllib.request,urllib.parse,time,collections
from concurrent.futures import ThreadPoolExecutor
IN='50c9509d-22c7-4a22-a47d-8c48425ef4a7'
def get(q):
    for k in range(5):
        try: return json.load(urllib.request.urlopen('https://api.gbif.org/v1/occurrence/search?'+urllib.parse.urlencode(q),timeout=90))
        except Exception as e: err=e; time.sleep(1)
    raise err
R=json.load(open('citas.json')); rc=lambda r:(round(r['lat']*2)/2,round(r['lon']*2)/2,int(r['iso'][:4]))  # rejilla de medio grado: basta para medir gente
T={rc(r) for r in R if r['g'].startswith('Boletus ')}; H=collections.Counter(rc(r) for r in R if not r['g'].startswith('Boletus ')); H={k for k,n in H.items() if n>=8}
J=[('plantas',*k) for k in T|H]+[('setas',*k) for k in T]; print(len(J),flush=True); t=time.time()
def f(j):
    g,la,lo,y=j; q=dict(geoDistance=f'{la},{lo},50km',year=y,limit=0,facet='eventDate',facetLimit=400); q.update(dict(kingdomKey=6,basisOfRecord='HUMAN_OBSERVATION',datasetKey=IN) if g=='plantas' else dict(kingdomKey=5))
    z=get(q); return j,{c['name'][:10]:c['count'] for c in (z['facets'][0]['counts'] if z['facets'] else []) if len(c['name'])>=10}
O={'plantas':{},'setas':{}}
with ThreadPoolExecutor(10) as ex:
    for i,(j,v) in enumerate(ex.map(f,J)):
        O[j[0]][f'{j[1]},{j[2]},{j[3]}']=v
        if i%500==0: print(i,round(time.time()-t),flush=True)
json.dump(O,open('esf.json','w')); print('hecho',round(time.time()-t))

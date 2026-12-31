from com import *
import json,urllib.request,urllib.parse,time,collections
from concurrent.futures import ThreadPoolExecutor
IN='50c9509d-22c7-4a22-a47d-8c48425ef4a7'
def get(q):
    for k in range(5):
        try: return json.load(urllib.request.urlopen('https://api.gbif.org/v1/occurrence/search?'+urllib.parse.urlencode(q),timeout=60))
        except Exception as e: err=e; time.sleep(1+k)
    raise err
R=json.load(open('citas_setas.json')); O=json.load(open('../bol2/esf.json')); 
try: O=json.load(open('esf.json'))
except Exception: pass
K={f"{round(r['lat']*2)/2},{round(r['lon']*2)/2},{r['iso'][:4]}" for r in R}; J=[(g,k) for g in('plantas','setas') for k in sorted(K) if k not in O[g]]; print('faltan',len(J),flush=True); t=time.time()
def f(j):
    if time.time()-t>95: return j,None
    g,k=j; la,lo,y=k.split(','); q=dict(geoDistance=f'{la},{lo},50km',year=y,limit=0,facet='eventDate',facetLimit=400); q.update(dict(kingdomKey=6,basisOfRecord='HUMAN_OBSERVATION',datasetKey=IN) if g=='plantas' else dict(kingdomKey=5))
    z=get(q); return j,{c['name'][:10]:c['count'] for c in (z['facets'][0]['counts'] if z['facets'] else []) if len(c['name'])>=10}
n=0
with ThreadPoolExecutor(14) as ex:
    for j,v in ex.map(f,J):
        if v is not None: O[j[0]][j[1]]=v; n+=1
json.dump(O,open('esf.json','w')); print('hechos',n,round(time.time()-t))

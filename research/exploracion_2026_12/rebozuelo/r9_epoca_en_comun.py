from com import *
import json,urllib.request,urllib.parse,collections
from concurrent.futures import ThreadPoolExecutor
def get(**q): return json.load(urllib.request.urlopen('https://api.gbif.org/v1/occurrence/search?'+urllib.parse.urlencode(q,doseq=True),timeout=60))
R=sum([get(taxonKey=k,country='ES',year='1950,2009',decimalLatitude='40,42.6',decimalLongitude='-7,-1.6',limit=300)['results'] for k in(5249504,5249496,5249523,5249494)],[])
ok={(x['eventDate'][:10],round(x['decimalLatitude'],2),round(x['decimalLongitude'],2)) for x in R if x.get('day') and x.get('month') and len(str(x.get('eventDate','')))>=10 and (x.get('coordinateUncertaintyInMeters') or 0)<=15000 and str(x['eventDate'])[5:10]!='01-01'}
print('centro antes de 2010',len(R),'con día y sitio',len(ok),sorted(collections.Counter(k[0][5:7] for k in ok).items()),sorted(collections.Counter(k[0][:3] for k in ok).items()))
E=json.load(open('../expansion/especies.json')); G={'Rebozuelo':['Cantharellus cibarius','Cantharellus pallens'],'Senderuela':['Marasmius oreades'],'Lengua de vaca':['Hydnum repandum'],'Trompetas y angula':['Craterellus cornucopioides','Craterellus lutescens','Craterellus tubaeformis'],'Parasol':['Macrolepiota procera'],'Perrechico':['Calocybe gambosa'],'Colmenillas':['Morchella'],'Negrilla':['Tricholoma terreum'],'Níscalo (referencia)':['Lactarius deliciosus'],'Seta de cardo (referencia)':['Pleurotus eryngii']}
BASE=dict(country='ES',hasCoordinate='true',hasGeospatialIssue='false',year='2010,2026',limit=0,facet='month',facetLimit=12)
def f(n):
    c=collections.Counter(); t=collections.Counter()
    for s in G[n]:
        k=E[s]['key']
        for q,o in((dict(BASE,taxonKey=k),t),(dict(BASE,taxonKey=k,decimalLatitude='40,42.6',decimalLongitude='-7,-1.6'),c)):
            for z in get(**q)['facets'][0]['counts']: o[int(z['name'])]+=z['count']
    a=[c[m] for m in range(1,13)]; b=[t[m]-c[m] for m in range(1,13)]; sa,sb=sum(a),sum(b); return n,sa,sb,sum(min(x/sa,y/sb) for x,y in zip(a,b)),sum(a[4:6])/sa,sum(b[4:6])/sb
with ThreadPoolExecutor(5) as ex: T=sorted(ex.map(f,G),key=lambda r:-r[3])
for n,sa,sb,o,p,q in T: print(f'{n:28s} centro {sa:4d} fuera {sb:5d} | época en común {o:.0%} | mayo-junio: centro {p:.0%}, fuera {q:.0%}')
json.dump([dict(seta=r[0],centro=r[1],fuera=r[2],epoca_en_comun=round(r[3],2),may_jun_centro=round(r[4],2),may_jun_fuera=round(r[5],2)) for r in T],open('epoca_comun.json','w'),ensure_ascii=False,indent=1)

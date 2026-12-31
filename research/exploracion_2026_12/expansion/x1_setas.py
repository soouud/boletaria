"""Los datos van en data/raw/exploracion/expansion, fuera del repositorio."""
import os
from pathlib import Path
RP = Path(__file__).resolve().parents[3]
(RP / "data/raw/exploracion/expansion").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/expansion")
import json,urllib.request,urllib.parse,concurrent.futures as cf,time
B='https://api.gbif.org/v1/'
def get(p,**k):
    u=B+p+'?'+urllib.parse.urlencode(k,doseq=True)
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-script'}),timeout=40))
        except Exception as e: time.sleep(1.5*(i+1)); err=e
    raise err
SP=['Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus','Lactarius deliciosus','Lactarius sanguifluus','Pleurotus eryngii','Cantharellus cibarius','Cantharellus pallens','Craterellus cornucopioides','Craterellus lutescens','Craterellus tubaeformis','Hydnum repandum','Morchella','Calocybe gambosa','Marasmius oreades','Hygrophorus marzuolus','Hygrophorus latitabundus','Tricholoma portentosum','Tricholoma terreum','Macrolepiota procera','Amanita caesarea','Agaricus campestris','Lepista nuda','Suillus luteus','Imleria badia','Russula cyanoxantha','Terfezia arenaria','Coprinus comatus','Pleurotus ostreatus']
CEN=dict(decimalLatitude='39.9,42.3',decimalLongitude='-6.2,-1.8')
def one(s):
    m=get('species/match',name=s,kingdom='Fungi'); k=m.get('acceptedUsageKey') or m.get('usageKey')
    b=dict(taxonKey=k,country='ES',hasCoordinate='true',hasGeospatialIssue='false',limit=0)
    r={'key':k,'match':m.get('canonicalName'),'acc':m.get('species'),'tipo':m.get('matchType')}
    r['es']=get('occurrence/search',**b)['count']
    x=get('occurrence/search',**b,year='2010,2026',coordinateUncertaintyInMeters='0,1000',facet=['month','license'],facetLimit=12); r['prec']=x['count']
    r['mes']={c['name']:c['count'] for f in x['facets'] if f['field']=='MONTH' for c in f['counts']}; r['lic']={c['name']:c['count'] for f in x['facets'] if f['field']=='LICENSE' for c in f['counts']}
    y=get('occurrence/search',**b,year='2010,2026',facet=['month'],facetLimit=12,**CEN); r['centro']=y['count']; r['mes_centro']={c['name']:c['count'] for f in y['facets'] for c in f['counts']}
    return s,r
with cf.ThreadPoolExecutor(5) as ex: R=dict(ex.map(one,SP))
json.dump(R,open('especies.json','w'),ensure_ascii=False,indent=1)
for s,r in R.items():
    lib=sum(v for k,v in r['lic'].items() if 'NC' not in k); t=sum(r['mes_centro'].values()) or 1
    print(f"{s:26s} {r['tipo'][:5]} ES {r['es']:5d} precisas {r['prec']:5d} libres {lib:5d} centro {r['centro']:4d} | meses centro",' '.join(f"{m}:{100*r['mes_centro'].get(str(m),0)//t}" for m in range(1,13)))

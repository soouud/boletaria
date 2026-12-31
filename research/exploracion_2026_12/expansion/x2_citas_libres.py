"""Los datos van en data/raw/exploracion/expansion, fuera del repositorio."""
import os
from pathlib import Path
RP = Path(__file__).resolve().parents[3]
(RP / "data/raw/exploracion/expansion").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/expansion")
import json,urllib.request,urllib.parse,concurrent.futures as cf,time
B='https://api.gbif.org/v1/occurrence/search?'
def get(**k):
    u=B+urllib.parse.urlencode(k,doseq=True)
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-script'}),timeout=40))
        except Exception as e: time.sleep(1.5*(i+1)); err=e
    raise err
E=json.load(open('especies.json'))
def one(s):
    b=dict(taxonKey=E[s]['key'],hasGeospatialIssue='false',year='2010,2026',limit=0,license=['CC0_1_0','CC_BY_4_0'],coordinateUncertaintyInMeters='0,5000')
    # península y sur de Francia, para ajustar con licencia libre
    a=get(**b,decimalLatitude='36,44.5',decimalLongitude='-9.6,3.4',facet=['month'],facetLimit=12); E[s]['libres_ajuste']=a['count']
    x=get(taxonKey=E[s]['key'],country='ES',hasGeospatialIssue='false',year='2010,2026',limit=0,facet=['year'],facetLimit=20); E[s]['años']=len(x['facets'][0]['counts']); E[s]['es2010']=x['count']; return s
with cf.ThreadPoolExecutor(5) as ex: list(ex.map(one,E))
json.dump(E,open('especies.json','w'),ensure_ascii=False,indent=1)
for s,r in sorted(E.items(),key=lambda t:-t[1]['libres_ajuste']): print(f"{s:28s} libres para ajustar {r['libres_ajuste']:5d} | España desde 2010 {r['es2010']:5d} | centro {r['centro']:4d}")

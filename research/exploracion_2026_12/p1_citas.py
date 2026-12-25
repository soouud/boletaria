import rutas
import json,urllib.request,urllib.parse,itertools
from concurrent.futures import ThreadPoolExecutor
def get(q):
    for k in range(5):
        try: return json.load(urllib.request.urlopen('https://api.gbif.org/v1/occurrence/search?'+urllib.parse.urlencode(q,doseq=True),timeout=90))
        except Exception as e: err=e
    raise err
SP=['Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus']
AY=['Boletaceae','Lactarius','Russula','Amanita','Cantharellus','Tricholoma','Suillus','Hydnum']  # micorrícicas: ayuda para aprender
def key(n): return json.load(urllib.request.urlopen('https://api.gbif.org/v1/species/match?'+urllib.parse.urlencode({'name':n,'kingdom':'Fungi','strict':'true'}),timeout=60))['usageKey']
def limpia(x,g):
    d={p[:10] for p in str(x.get('eventDate','')).split('/')}
    if len(d)!=1 or len(min(d))!=10 or not x.get('day') or (x.get('coordinateUncertaintyInMeters') or 0)>15000: return None
    la,lo=x['decimalLatitude'],x['decimalLongitude']
    if not(36<=la<=47 and -10<=lo<=18): return None
    return dict(g=g,sp=x.get('species'),iso=min(d),lat=la,lon=lo,unc=x.get('coordinateUncertaintyInMeters'),c=x['countryCode'],lic=x.get('license','')[-30:],ob=x.get('recordedBy'))
def job(j):
    n,k,c,y=j; out=[]; off=0; q=dict(taxonKey=k,country=c,year=y,hasCoordinate='true',hasGeospatialIssue='false',limit=300)
    if c=='FR': q['decimalLatitude']='42,47'
    while off<9000:
        r=get(dict(q,offset=off)); out+=[z for z in(limpia(x,n) for x in r['results']) if z]; off+=300
        if r['endOfRecords']: break
    return out
K={n:key(n) for n in SP+AY}; print(K,flush=True)
J=[(n,K[n],c,y) for n in SP for c in('ES','PT','FR','IT') for y in range(2010,2027)]+[(n,K[n],'ES',y) for n in AY for y in range(2010,2027)]
seen=set(); R=[]
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(job,J):
        for x in r:
            k=(x['g'],x['sp'],x['iso'],round(x['lat'],2),round(x['lon'],2))
            if k not in seen: seen.add(k); R.append(x)
json.dump(R,open('citas.json','w')); import collections; print(len(R),collections.Counter((x['g'],x['c']) for x in R).most_common(40))

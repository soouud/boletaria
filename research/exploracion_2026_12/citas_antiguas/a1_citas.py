from lee import S
import json,urllib.request,urllib.parse,time,collections
from concurrent.futures import ThreadPoolExecutor
def get(q,u='occurrence/search'):
    for k in range(6):
        try: return json.load(urllib.request.urlopen('https://api.gbif.org/v1/'+u+'?'+urllib.parse.urlencode(q,doseq=True),timeout=90))
        except Exception as e: err=e; time.sleep(1.5*k+.5)
    raise err
G={'edulis':['Boletus edulis'],'pinophilus':['Boletus pinophilus'],'aereus':['Boletus aereus'],'reticulatus':['Boletus reticulatus'],'niscalo':['Lactarius deliciosus','Lactarius sanguifluus','Lactarius vinosus','Lactarius quieticolor','Lactarius semisanguifluus'],'cardo':['Pleurotus eryngii']}
K={g:[(lambda m:m.get('acceptedUsageKey') or m['usageKey'])(get(dict(name=n,strict='true',kingdom='Fungi'),'species/match')) for n in l] for g,l in G.items()}; print(K)
MAL=('cultiv','supermerc','tienda','comprad'); mot=collections.Counter()
def limpia(x,g):
    ds={p[:10] for p in str(x.get('eventDate','')).split('/')}
    if len(ds)!=1 or len(min(ds))!=10 or not x.get('day'): mot['sin día']+=1; return None
    if min(ds)[5:]=='01-01': mot['1 de enero']+=1; return None
    if (x.get('coordinateUncertaintyInMeters') or 0)>15000: mot['sitio impreciso']+=1; return None
    if any(m in str(x.get('occurrenceRemarks','')).lower() for m in MAL): mot['comprada o cultivada']+=1; return None
    la,lo=x['decimalLatitude'],x['decimalLongitude']
    if not(36<=la<=44.5 and -10<=lo<=4.5): mot['fuera de la península']+=1; return None
    return dict(g=g,sp=x.get('species'),iso=min(ds),lat=la,lon=lo,unc=x.get('coordinateUncertaintyInMeters'),c=x['countryCode'],lic=x.get('license','')[-30:],ob=x.get('recordedBy'),bor=x.get('basisOfRecord'),id=x.get('key'),ds=x.get('datasetKey'),dsn=x.get('datasetName'),alt=x.get('elevation'),inst=x.get('institutionCode'))
def job(j):
    g,k,c,y=j; out=[]; off=0
    while True:
        r=get(dict(taxonKey=k,country=c,year=y,hasCoordinate='true',hasGeospatialIssue='false',limit=300,offset=off)); out+=[z for z in(limpia(x,g) for x in r['results']) if z]; off+=300
        if r['endOfRecords']: return out
J=[(g,k,c,y) for g,l in K.items() for k in l for c in('ES','PT') for y in('1940,1984','1985,1999','2000,2005','2006,2009')]
seen=set(); R=[]
with ThreadPoolExecutor(10) as ex:
    for r in ex.map(job,J):
        for x in r:
            k=(x['g'],x['iso'],round(x['lat'],2),round(x['lon'],2))
            if k in seen: mot['repetida']+=1
            else: seen.add(k); R.append(x)
json.dump(R,open('citas.json','w')); print(len(R),'descartadas',dict(mot))
ce=lambda x:x['c']=='ES' and 40<=x['lat']<=42.6 and -7<=x['lon']<=-1.6; li=lambda x:'/by/' in x['lic'] or 'zero' in x['lic']
for g in G:
    r=[x for x in R if x['g']==g]; q=[x for x in r if ce(x)]
    print(f"{g:12s} total {len(r):4d} libres {sum(map(li,r)):4d} | centro {len(q):4d} años {len({x['iso'][:4] for x in q}):2d} | desde 1975 {sum(x['iso']>='1975' for x in r)} | precisas<=1km {sum((x['unc'] or 1e9)<=1000 for x in r)} sin precisión {sum(x['unc'] is None for x in r)} | {collections.Counter(x['bor'] for x in r).most_common(3)}")
print(collections.Counter(x['iso'][:3] for x in R)); print(collections.Counter(x['lic'] for x in R)); print(collections.Counter(x['ds'] for x in R).most_common(8))

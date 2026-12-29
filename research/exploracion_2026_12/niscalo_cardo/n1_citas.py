import json,urllib.request,urllib.parse,time,collections
from concurrent.futures import ThreadPoolExecutor
def get(q,u='occurrence/search'):
    for k in range(6):
        try: return json.load(urllib.request.urlopen('https://api.gbif.org/v1/'+u+'?'+urllib.parse.urlencode(q,doseq=True),timeout=90))
        except Exception as e: err=e; time.sleep(1.5*k+.5)
    raise err
G={'niscalo':['Lactarius deliciosus','Lactarius sanguifluus','Lactarius vinosus','Lactarius quieticolor','Lactarius semisanguifluus'],'cardo':['Pleurotus eryngii'],'ery':['Eryngium campestre']}
MAL=('cultiv','supermerc','tienda','kit','store','grocery','comprad')
def limpia(x,g):
    d={p[:10] for p in str(x.get('eventDate','')).split('/')}
    if len(d)!=1 or len(min(d))!=10 or not x.get('day') or (x.get('coordinateUncertaintyInMeters') or 0)>15000: return None
    if any(m in str(x.get('occurrenceRemarks','')).lower() for m in MAL) or x.get('degreeOfEstablishment') in('managed','cultivated'): return None
    la,lo=x['decimalLatitude'],x['decimalLongitude']
    if not(36<=la<=47 and -10<=lo<=18): return None
    return dict(g=g,sp=x.get('species'),iso=min(d),lat=la,lon=lo,unc=x.get('coordinateUncertaintyInMeters'),c=x['countryCode'],lic=x.get('license','')[-30:],ob=x.get('recordedBy'),bor=x.get('basisOfRecord'),inat='iNaturalist' in str(x.get('datasetName','')))
def job(j):
    g,k,c,y=j; out=[]; off=0; q=dict(taxonKey=k,country=c,year=y,hasCoordinate='true',hasGeospatialIssue='false',limit=300)
    if g=='ery': q.update(decimalLatitude='40,42.6',decimalLongitude='-7,-1.6',coordinateUncertaintyInMeters='0,250')
    if c=='FR': q['decimalLatitude']='42,47'
    while off<6000:
        r=get(dict(q,offset=off)); out+=[z for z in(limpia(x,g) for x in r['results']) if z]; off+=300
        if r['endOfRecords']: break
    return out
import sys
Q=sys.argv[1]
J=[(g,get(dict(name=n,strict='true',kingdom='Plantae' if g=='ery' else 'Fungi'),'species/match')['usageKey'],c,y) for g,l in G.items() if (g=='ery')==(Q=='ery') for n in l for c in(('ES',) if g=='ery' else ('ES','PT','FR','IT')) for y in(range(2010,2027) if g=='ery' else ('2010,2016','2017,2020','2021,2023','2024,2026'))]
seen=set(); R=[]; t=time.time()
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(job,J):
        for x in r:
            k=(x['g'],x['iso'],round(x['lat'],2),round(x['lon'],2))
            if k not in seen: seen.add(k); R.append(x)
json.dump(R,open('nc/citas_'+Q+'.json','w')); print(round(time.time()-t),len(R),collections.Counter((x['g'],x['c']) for x in R)); 
for g in G: 
    if (g=='ery')!=(Q=='ery'): continue
    r=[x for x in R if x['g']==g]; print(g,'<=250 m',sum((x['unc'] or 1e9)<=250 for x in r),'libres',sum('/by/' in x['lic'] or 'zero' in x['lic'] for x in r),'mes',sorted(collections.Counter(x['iso'][5:7] for x in r if x['c']=='ES').items()),'centro',sum(40<=x['lat']<=42.6 and -7<=x['lon']<=-1.6 for x in r))

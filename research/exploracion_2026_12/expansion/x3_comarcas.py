"""Los datos van en data/raw/exploracion/expansion, fuera del repositorio."""
import os
from pathlib import Path
RP = Path(__file__).resolve().parents[3]
(RP / "data/raw/exploracion/expansion").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/expansion")
import json,urllib.request,urllib.parse,concurrent.futures as cf,time,math
B='https://api.gbif.org/v1/occurrence/search?'
def get(**k):
    u=B+urllib.parse.urlencode(k,doseq=True)
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-script'}),timeout=40))
        except Exception as e: time.sleep(1.5*(i+1)); err=e
    raise err
E=json.load(open('especies.json')); K=lambda *s:[E[x]['key'] for x in s]
BO=K('Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus'); NI=K('Lactarius deliciosus','Lactarius sanguifluus'); CA=K('Pleurotus eryngii'); NU=K('Cantharellus cibarius','Cantharellus pallens','Craterellus cornucopioides','Craterellus lutescens','Craterellus tubaeformis','Hydnum repandum','Morchella','Calocybe gambosa','Marasmius oreades','Hygrophorus marzuolus','Tricholoma portentosum','Macrolepiota procera','Amanita caesarea')
C={'*Lozoya':(40.88,-3.82),'*Alto Guadarrama':(40.775,-4.03),'*Rincón':(41.06,-3.48),'*Sierra Oeste':(40.3,-4.375),'*Pinar Grande':(41.82,-2.88),'*Urbión':(41.98,-2.82),'*Segovia':(40.89,-4.08),'*Gredos-Tiemblo':(40.365,-4.68),
'Pinares de Burgos':(41.98,-3.08),'Demanda burgalesa':(42.23,-3.15),'Montaña Palentina':(42.87,-4.5),'Sanabria':(42.1,-6.68),'Aliste-Culebra':(41.92,-6.35),'Sierra de Francia':(40.49,-6.11),'El Rebollar':(40.33,-6.65),'Bierzo-Ancares':(42.72,-6.7),'Riaza-Ayllón':(41.24,-3.47),'Tierra de Pinares':(41.24,-4.45),'Almazán':(41.45,-2.6),'Moncayo':(41.78,-1.83),'Gredos norte':(40.38,-5.02),'Tiétar':(40.22,-5.05),
'Sierra Norte Guadalajara':(41.2,-3.27),'Alto Tajo':(40.68,-1.95),'Serranía de Cuenca':(40.33,-1.9),'Albarracín':(40.5,-1.6),'Gúdar':(40.38,-0.7),'Jacetania':(42.68,-0.6),'Sobrarbe':(42.52,0.1),'Ezcaray':(42.3,-3.0),'Cameros':(42.07,-2.68),'Ultzama':(43.0,-1.67),'Irati-Roncesvalles':(42.97,-1.25),'Jerte-Vera':(40.15,-5.8),'Sierra de Gata':(40.25,-6.6),'Villuercas':(39.5,-5.4),'Aracena':(37.9,-6.65),'Alcornocales':(36.4,-5.5),'Berguedà':(42.15,1.85),'Ripollès':(42.3,2.2),'Montseny':(41.78,2.4),"Val d'Aran":(42.72,0.8),'Prades':(41.3,1.0),'Redes':(43.15,-5.45),'Courel':(42.6,-7.15),'Izki':(42.7,-2.5)}
CI={'Madrid':(40.42,-3.70,6.8),'Barcelona':(41.39,2.17,5.2),'Valencia':(39.47,-.38,1.6),'Sevilla':(37.39,-5.99,1.5),'Zaragoza':(41.65,-.89,.77),'Bilbao':(43.26,-2.93,1.0),'Valladolid':(41.65,-4.72,.41),'Burgos':(42.34,-3.70,.2),'Logroño':(42.46,-2.45,.2),'Pamplona':(42.81,-1.64,.37),'Vitoria':(42.85,-2.67,.26),'Donostia':(43.32,-1.98,.44),'Salamanca':(40.97,-5.66,.21),'León':(42.6,-5.57,.2),'Oviedo-Gijón':(43.45,-5.75,.8),'Santander':(43.46,-3.81,.38),'Cáceres-Badajoz':(39.1,-6.6,.35),'Toledo':(39.86,-4.02,.13),'Girona':(41.98,2.82,.35),'Tarragona':(41.12,1.24,.45),'Lleida':(41.62,.62,.2),'Vigo-Ourense':(42.3,-8.2,.8),'Coruña':(43.3,-8.3,.7),'Málaga-Cádiz':(36.6,-5.3,1.8),'Castellón':(39.99,-.05,.35)}
def km(a,b,c,d): p=math.radians; h=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2; return 12742*math.asin(h**.5)
def one(x):
    n,(la,lo)=x; dl=.18; do=.18/math.cos(math.radians(la)); b=dict(decimalLatitude=f'{la-dl:.3f},{la+dl:.3f}',decimalLongitude=f'{lo-do:.3f},{lo+do:.3f}',country='ES',year='2010,2026',limit=0,hasGeospatialIssue='false')
    r={k:get(taxonKey=v,**b)['count'] for k,v in dict(bol=BO,nis=NI,car=CA,nue=NU).items()}; r['hongos']=get(taxonKey=5,**b)['count']
    D=[(c,km(la,lo,q[0],q[1])*1.3,q[2]) for c,q in CI.items()]; r['pob']=round(sum(p for _,d,p in D if d<=160),1); r['madrid']=round(km(la,lo,40.42,-3.70)*1.3); r['cerca']=min(D,key=lambda t:t[1])[0]
    return n,r
with cf.ThreadPoolExecutor(6) as ex: R=dict(ex.map(one,C.items()))
json.dump({n:dict(R[n],lat=C[n][0],lon=C[n][1]) for n in C},open('comarcas.json','w'),ensure_ascii=False,indent=1)
for n in C: r=R[n]; print(f"{n:26s} bol {r['bol']:4d} nís {r['nis']:4d} cardo {r['car']:3d} nuevas {r['nue']:4d} hongos {r['hongos']:6d} | pob<2h {r['pob']:4.1f} M | Madrid {r['madrid']:4d} km")

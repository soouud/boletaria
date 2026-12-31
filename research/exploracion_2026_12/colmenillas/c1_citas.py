from com import *
import json,collections,time; from concurrent.futures import ThreadPoolExecutor
src=open(RP+'research/exploracion_2026_12/niscalo_cardo/n1_citas.py').read().replace("return dict(g=g,","return dict(g=g,rem=str(x.get('occurrenceRemarks',''))[:300],hab=str(x.get('habitat',''))[:200],"); exec(src[:src.index('import sys\nQ=')].replace("x['decimalLatitude']","x.get('decimalLatitude',0)"))
K={'reb':[2594601],'gyr':[2593331],'ver':[5259065]}
J=[(g,k,c,y) for g,l in K.items() for k in l for c in('ES','PT','FR','IT') for y in('2010,2016','2017,2020','2021,2023','2024,2026')]
R=[];seen=set()
with ThreadPoolExecutor(10) as ex:
    for r in ex.map(job,J):
        for x in r:
            k=(x['g'],x['iso'],round(x['lat'],2),round(x['lon'],2))
            if k not in seen: seen.add(k); R.append(x)
json.dump([x for x in R if x['g']=='reb'],open('citas_setas.json','w')); json.dump([x for x in R if x['g']!='reb'],open('confusiones.json','w'))
cen=lambda x:x['c']=='ES' and 40<=x['lat']<=42.6 and -7<=x['lon']<=-1.6; lib=lambda x:'/by/' in x['lic'] or 'zero' in x['lic']
for g in K:
    r=[x for x in R if x['g']==g]; print(g,len(r),collections.Counter(x['c'] for x in r),'libres fuera',sum(lib(x) and not cen(x) for x in r),'centro',sum(map(cen,r)),'centro<=250',sum(cen(x) and (x['unc'] or 1e9)<=250 for x in r))
    print('  meses centro',sorted(collections.Counter(int(x['iso'][5:7]) for x in r if cen(x)).items())); print('  meses España fuera',sorted(collections.Counter(int(x['iso'][5:7]) for x in r if not cen(x) and x['c']=='ES').items()))

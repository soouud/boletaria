from lee import S
# días con citas de hongos y de plantas a 50 km, por cuadro de medio grado y año; y especies distintas ese día y sitio
import json,urllib.request,urllib.parse,time,sys; from concurrent.futures import ThreadPoolExecutor
exec(open(__file__.replace('a2_esfuerzo','a1_citas')).read().split('G={')[0])
R=[r for r in json.load(open('citas.json')) if r['iso']>='1975']; K=sorted({f"{round(r['lat']*2)/2},{round(r['lon']*2)/2},{r['iso'][:4]}" for r in R}); print(len(K),flush=True)
import re
def dias(z):
    o={}
    for c in (z['facets'][0]['counts'] if z['facets'] else []):
        if re.fullmatch(r'\d{4}-\d\d-\d\d(T.*)?',c['name']): o[c['name'][:10]]=o.get(c['name'][:10],0)+c['count']
    return o
def f(j):
    g,k=j; la,lo,y=k.split(','); z=get(dict(geoDistance=f'{la},{lo},50km',year=y,limit=0,facet='eventDate',facetLimit=400,taxonKey=6 if g=='plantas' else 5)); return j,dias(z)
O={'plantas':{},'setas':{}}
with ThreadPoolExecutor(14) as ex:
    for (g,k),v in ex.map(f,[(g,k) for g in O for k in K]): O[g][k]=v
json.dump(O,open('esf.json','w'))
L=sorted({(r['iso'],round(r['lat'],3),round(r['lon'],3)) for r in R}); print('salidas',len(L),flush=True)
def s(l): z=get(dict(geoDistance=f'{l[1]},{l[2]},2km',eventDate=l[0],taxonKey=5,limit=0,facet='speciesKey',facetLimit=60)); return '|'.join(map(str,l)),len(z['facets'][0]['counts']) if z['facets'] else 0
with ThreadPoolExecutor(14) as ex: json.dump(dict(ex.map(s,L)),open('salidas.json','w'))
print('hecho')

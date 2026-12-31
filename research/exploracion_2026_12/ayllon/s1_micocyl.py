"""Lee la página pública de Micocyl para saber qué montes tienen permiso. Su mapa no se puede copiar: solo sirve para comprobar."""
import os,sys; from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; sys.path[:0]=[RP+'src']; os.makedirs(RP+'data/raw/exploracion/ayllon/fich',exist_ok=True); os.chdir(RP+'data/raw/exploracion/ayllon')
import re,json
s=open('seg.html',encoding='utf-8',errors='ignore').read()
m=max(re.finditer(r'jQuery\.extend\(Drupal\.settings,\s*(\{.*?\})\);',s,re.S),key=lambda m:len(m.group(1))); print(len(m.group(1)))
d=json.loads(m.group(1)); print(list(d)[:40]); L=d.get('leaflet'); print(type(L),len(L))
for i,x in enumerate(L):
    print(i,list(x)); f=x.get('features',[]); print('  map',str(x.get('map'))[:300]); print('  n features',len(f)); 
    for q in f[:3]: print('   ',{k:(str(v)[:200]) for k,v in q.items()})
json.dump(L,open('leaf.json','w'))


import json,sys,collections,numpy as np; pass
from boletus_madrid.geo.crs import wgs84_to_utm30n; from shapely.geometry import Polygon,box,mapping,shape; from shapely.ops import unary_union; from shapely.validation import make_valid
L=json.load(open('leaf.json'))[0]['features']; O=[]
def poly(ps):
    x,y=wgs84_to_utm30n(np.array([p['lon'] for p in ps]),np.array([p['lat'] for p in ps])); return make_valid(Polygon(np.c_[x,y])) if len(ps)>3 else None
print(collections.Counter(f['type'] for f in L),collections.Counter(json.dumps(f.get('options')) for f in L).most_common(6))
for f in L:
    if 'component' not in f and 'points' not in f: print(f['type'],str(f)[:150]); continue
    P=[poly(c['points']) for c in (f['component'] if 'component' in f else [f])]; P=[p for p in P if p is not None]; g=None
    for p in P: g=p if g is None else g.symmetric_difference(p)  # anillos interiores = huecos
    O.append(dict(n=f['label'],u=f['popup'].split('"')[1],g=g,o=f.get('options')))
print(len(O),'suma ha',round(sum(o['g'].area for o in O)/1e4),'unión ha',round(unary_union([o['g'] for o in O]).area/1e4))
c=lambda lo,la:tuple(float(v[0]) for v in wgs84_to_utm30n(np.array([lo]),np.array([la])))
B=box(*c(-3.62,41.10),*c(-3.10,41.36)); q=[o for o in O if o['g'].intersects(B)]; print('en la zona',len(q),round(sum(o['g'].intersection(B).area for o in q)/1e4),'ha')
for o in sorted(q,key=lambda o:-o['g'].area): x,y=o['g'].representative_point().coords[0]; print('  ',o['n'],round(o['g'].area/1e4),'ha',o['u'])
import pickle; pickle.dump(O,open('sg2.pkl','wb'))


import pickle,re,html,json,time,urllib.request,os,collections; from concurrent.futures import ThreadPoolExecutor
O=pickle.load(open('sg2.pkl','rb'))
def f(o):
    p='fich/'+o['u'].split('/')[-1]+'.html'
    if not os.path.exists(p):
        for k in range(3):
            try: b=urllib.request.urlopen(urllib.request.Request('https://www.micocyl.es'+o['u'],headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read(); open(p,'wb').write(b); time.sleep(.3); break
            except Exception as e: time.sleep(2)
        else: return None
    t=open(p,errors='ignore').read(); t=re.sub(r'<(script|style)[\s\S]*?</\1>',' ',t); t=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',t))); g=lambda r:(lambda m:m[1].strip() if m else None)(re.search(r,t))
    return dict(n=o['n'],tram=g(r'En tramitación: (\w+)'),prop=g(r'Propietario: (.*?) Presión'),ha=g(r'Superficie del monte: ([\d.,]+)'),act=g(r'Actualizado: (\S+)'),hab=g(r'Hábitats productores: (.*?) (?:Especies|Leyenda)'),col=(o['o'] or {}).get('color'),acot=g(r'Acotado: (.*?) En tram'))
with ThreadPoolExecutor(4) as ex: R=list(ex.map(f,O))
json.dump(R,open('fichas.json','w'),ensure_ascii=False,indent=0); print(sum(r is None for r in R),'fallos'); R2=[r for r in R if r]
print(collections.Counter((r['col'],r['tram'],r['acot']) for r in R2)); print(collections.Counter((r['act'] or '')[-4:] for r in R2))

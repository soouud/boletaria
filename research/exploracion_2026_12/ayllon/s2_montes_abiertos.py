"""Busca esos montes en el catálogo abierto de la Junta. Antes hay que bajar las capas montes:montes_cyl_*_vw de IDECyL."""
import os,sys; from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; sys.path[:0]=[RP+'src']; os.makedirs(RP+'data/raw/exploracion/ayllon/fich',exist_ok=True); os.chdir(RP+'data/raw/exploracion/ayllon')
import json,pickle,collections; from shapely.geometry import shape,box; from shapely.validation import make_valid; from shapely.ops import unary_union; from shapely.strtree import STRtree; import numpy as np,sys; from boletus_madrid.geo.crs import wgs84_to_utm30n
O=pickle.load(open('sg2.pkl','rb')); R=json.load(open('fichas.json')); M=[]
for l in('mup','propiedad_cyl','contratados_jcyl','protectores'):
    for f in json.load(open(f'l_montes_cyl_{l}_vw.json'))['features']:
        if f.get('geometry'): M.append((l,f['properties'],make_valid(shape(f['geometry']))))
print(collections.Counter(m[0] for m in M)); T=STRtree([m[2] for m in M]); c=lambda lo,la:tuple(float(v[0]) for v in wgs84_to_utm30n(np.array([lo]),np.array([la]))); B=box(*c(-3.62,41.10),*c(-3.10,41.36)); out=[]
for o,r in zip(O,R):
    g=make_valid(o['g']); b=[]
    for i in T.query(g):
        a=M[i][2].intersection(g).area
        if a>.02*min(g.area,M[i][2].area) and a>1e4: b.append((round(a/g.area,2),round(a/M[i][2].area,2),M[i][0],M[i][1].get('v_mup') or M[i][1].get('v_nummonte'),M[i][1]['n_monte'],M[i][1]['n_mun'],int(i)))
    b.sort(reverse=True); cub=unary_union([M[x[6]][2] for x in b if x[1]>.8]).intersection(g).area/g.area if b else 0; out.append(dict(r,zona=bool(g.intersects(B)),area=g.area/1e4,cub=cub,match=b))
json.dump(out,open('cruce.json','w'),ensure_ascii=False); z=[x for x in out if x['zona']]
print('todo el acotado: superficie',round(sum(x['area'] for x in out)),'cubierta por montes abiertos enteros',round(sum(x['area']*x['cub'] for x in out)))
for t in('no','si'): q=[x for x in z if x['tram']==t]; print('ZONA, en tramitación',t,':',len(q),'montes',round(sum(x['area'] for x in q)),'ha; con capa abierta',round(sum(x['area']*x['cub'] for x in q)),'ha')
for x in sorted(z,key=lambda x:-x['area']): print(f"{x['tram']:2s} {x['area']:6.0f} ha cub {x['cub']:.2f} | {x['n'][:34]:34s} | {str(x['prop'])[:36]:36s} | {(x['hab'] or '')[:60]} | {[(m[0],m[1],m[2][:6],m[3],m[5]) for m in x['match'][:3]]}")

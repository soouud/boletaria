"""Hectáreas de bosque por situación legal. Capas de iepnb.gob.es: propiedad_montes_2025, ttmm y mapa forestal."""
import os,sys; from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; sys.path[:0]=[RP+'src']; os.makedirs(RP+'data/raw/exploracion/ayllon/fich',exist_ok=True); os.chdir(RP+'data/raw/exploracion/ayllon')
import json,numpy as np,collections; from shapely.geometry import shape,box,Point; from shapely.validation import make_valid; from shapely.ops import unary_union; from rasterio.features import rasterize; from rasterio.transform import from_origin
import sys; from boletus_madrid.geo.crs import wgs84_to_utm30n
c=lambda lo,la:tuple(float(v[0]) for v in wgs84_to_utm30n(np.array([lo]),np.array([la])))
D=json.load(open('mfe.json'))['features']; X0,Y1,W,H,R=448000,4580000,1000,600,50; T=from_origin(X0,Y1,R,R); ras=lambda S,dt='int32',fill=0: rasterize(S,out_shape=(H,W),transform=T,fill=fill,dtype=dt)
sp=collections.Counter(f['properties'].get('nom_sp1') for f in D).most_common(12); COD={f['properties']['id_sp1']:f['properties'].get('nom_sp1') for f in D}
tree=ras([(f['geometry'],int(f['properties'].get('id_sp1') or 0)) for f in D if f.get('geometry') and (f['properties'].get('id_sp1') or 0)>0]); fcc=ras([(f['geometry'],int(f['properties'].get('nm_fccarb') or 0)) for f in D if f.get('geometry')])
mad=json.load(open(RP+'data/raw/forest_oficial/madrid_municipios.json'))['features']; M=ras([(f['geometry'],1) for f in mad])
import pickle; P=json.load(open('propiedad_montes.json'))['features']; NU=ras([(f['geometry'],1 if 'Guadalajara' in f['properties']['list_nombres_nuts3'] else 2) for f in P if f['properties']['list_nombres_nuts3'] in('Guadalajara','Segovia')])
np.savez('ras.npz',tree=tree,fcc=fcc,mad=M); print({COD.get(k):int((tree==k).sum()*.25) for k in np.unique(tree) if k and (tree==k).sum()*.25>300})


import json,numpy as np,pickle,sys,re; from shapely.geometry import shape,box; from shapely.validation import make_valid; from rasterio.features import rasterize; from rasterio.transform import from_origin
from boletus_madrid.geo.crs import wgs84_to_utm30n
c=lambda lo,la:tuple(float(v[0]) for v in wgs84_to_utm30n(np.array([lo]),np.array([la])))
Z=np.load('ras.npz'); tree,fcc,mad=Z['tree'],Z['fcc'],Z['mad']>0; H,W=tree.shape; T=from_origin(448000,4580000,50,50); ras=lambda S: rasterize([(g,1) for g in S if g is not None],out_shape=(H,W),transform=T,fill=0,dtype='uint8')>0 if S else np.zeros((H,W),bool)
TT=json.load(open('ttmm.json'))['features']; k=[a for a in TT[0]['properties']]; print({a:str(TT[0]['properties'][a])[:40] for a in k})
nm=next(a for a in k if 'nom' in a.lower() or 'mun' in a.lower()); 
P=[(f['properties'],make_valid(shape(f['geometry']))) for f in json.load(open('propiedad_montes.json'))['features']]; gu=lambda n:[g for p,g in P if p['monte_ca']==f'GU{n}']
X=json.load(open('cruce.json')); M=[]
for l in('mup','propiedad_cyl','contratados_jcyl','protectores'):
    for f in json.load(open(f'l_montes_cyl_{l}_vw.json'))['features']:
        if f.get('geometry'): M.append((l,f['properties'],make_valid(shape(f['geometry']))))
si=[M[m[6]][2] for x in X if x['tram']=='no' for m in x['match'] if m[1]>.8]; tr=[M[m[6]][2] for x in X if x['tram']=='si' for m in x['match'] if m[1]>.6]
cot={f['properties']['c_clave_id']:make_valid(shape(f['geometry'])) for f in json.load(open(RP+'data/raw/legal_oficial/cyl_cotos.json'))['features'] if f['properties']['c_clave_id'].startswith('SG-')}
CLM=ras([make_valid(shape(f['geometry'])) for f in TT if str(f['properties'].get('pro_ine')).strip()=='19']); print('CLM px',CLM.sum())
A=dict(sg2=ras(si),sg2_tram=ras(tr),sg5=ras([cot[c_] for c_ in('SG-50005',)]),sg3=ras([cot['SG-50003']]),mupcyl=ras([m[2] for m in M]),cuarteles=ras(gu(233)),perm=ras(sum([gu(n) for n in(23,13,14,15,38,4,21,22,20,12)],[])),pubgu=ras([g for p,g in P if str(p['monte_ca']).startswith('GU')]))
print({n:(round(sum(g.area for g in gu(n))/1e4),next((p['monte'][:30] for p,_ in P if p['monte_ca']==f'GU{n}'),None)) for n in(23,13,14,15,38,4,21,22,20,12,233)})
np.savez('capas.npz',CLM=CLM,**A); yy,xx=np.mgrid[0:H,0:W]; X_=448000+50*(xx+.5); Y_=4580000-50*(yy+.5); bos=(tree>0)&(fcc>=10)
def cuenta(nom,lo0,lo1,la0,la1):
    x0,y0=c(lo0,la0); x1,y1=c(lo1,la1); B=(X_>=x0)&(X_<=x1)&(Y_>=y0)&(Y_<=y1)&~mad; f=lambda m:int((m&bos&B).sum()*.25); s=~CLM; r={}
    q=B.copy(); o=[('SEG permiso en vigor (SG-50002/5/3)',s&(A['sg2']|A['sg5']|A['sg3'])),('SEG en tramitación',s&A['sg2_tram']),('SEG otro monte público',s&A['mupcyl']),('SEG particular o sin dato',s),('GUA Los Cuarteles (Hayedo dentro)',CLM&A['cuarteles']),('GUA permiso municipal',CLM&A['perm']),('GUA otro monte público',CLM&A['pubgu']),('GUA particular o sin dato',CLM)]; ya=np.zeros_like(B); tot=f(B)
    print('\n',nom,'superficie km2',round(B.sum()*.0025),'bosque ha',tot)
    for n,m in o: v=f(m&~ya); ya|=m; r[n]=v; print(f'   {n:40s}{v:7d} ha {100*v/tot:4.0f} %')
    return r
R={n:cuenta(n,*b) for n,b in {'Propuesta entera':(-3.45,-3.05,41.14,41.30),'Riaza-Hayedo':(-3.48,-3.26,41.15,41.31),'Cantalojas-Galve-Condemios':(-3.30,-3.05,41.14,41.27)}.items()}; json.dump(R,open('cuenta.json','w'),ensure_ascii=False)

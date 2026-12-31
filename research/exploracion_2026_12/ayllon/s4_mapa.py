"""Dibuja docs/knowledge/expansion/img/ayllon_permisos.png"""
import os,sys; from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; sys.path[:0]=[RP+'src']; os.makedirs(RP+'data/raw/exploracion/ayllon/fich',exist_ok=True); os.chdir(RP+'data/raw/exploracion/ayllon')
import json,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.patches import Patch,Rectangle; from shapely.geometry import shape; import sys; from boletus_madrid.geo.crs import wgs84_to_utm30n
Z=np.load('ras.npz'); A=np.load('capas.npz'); H,W=Z['tree'].shape; bos=(Z['tree']>0)&(Z['fcc']>=10); CLM=A['CLM']; mad=Z['mad']>0; s=~CLM&~mad
K=np.zeros((H,W),int); K[bos&CLM]=2; K[bos&s]=4; K[bos&s&A['sg2_tram']]=4; K[bos&s&(A['sg2']|A['sg5']|A['sg3'])]=1; K[bos&CLM&A['perm']]=1; K[CLM&A['cuarteles']&bos]=3; K[mad]=0
col={1:'#257de0',2:'#00b894',3:'#dc3c3d',4:'#b9b9b4'}; im=np.ones((H,W,3)); im[:]=np.array([247,246,242])/255
for k,c in col.items(): im[K==k]=[int(c[i:i+2],16)/255 for i in(1,3,5)]
im[mad]=[.90,.90,.89]
ext=(448000,498000,4550000,4580000); f,a=plt.subplots(figsize=(11,7.9),dpi=130); plt.rcParams['font.family']='DejaVu Sans'; a.imshow(im,extent=ext,interpolation='nearest')
xs=np.linspace(448025,497975,W); ys=np.linspace(4579975,4550025,H); plt.rcParams['hatch.linewidth']=.9
for k,h,c in((3,'////','#7d1415'),(4,'....','#6d6d68')): a.contourf(xs,ys,(K==k).astype(float),levels=[.5,1.5],colors='none',hatches=[h]); 
for f_ in json.load(open('ttmm.json'))['features']:
    g=shape(f_['geometry']); 
    for p in(g.geoms if hasattr(g,'geoms') else [g]): x,y=p.exterior.xy; a.plot(x,y,color='#8d8d88',lw=.45,zorder=3)
prov=[shape(f_['geometry']).buffer(5) for f_ in json.load(open('ttmm.json'))['features'] if str(f_['properties']['pro_ine'])=='19']; from shapely.ops import unary_union; U=unary_union(prov)
for p in(U.geoms if hasattr(U,'geoms') else [U]): x,y=p.exterior.xy; a.plot(x,y,color='#191919',lw=1.5,zorder=4)
c=lambda lo,la:tuple(float(v[0]) for v in wgs84_to_utm30n(np.array([lo]),np.array([la])))
for n,b,ox in(('Cantalojas–Galve',(-3.30,-3.05,41.14,41.27),0),('Riaza',(-3.52,-3.28,41.16,41.32),0)):
    x0,y0=c(b[0],b[2]); x1,y1=c(b[1],b[3]); a.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,ec='#191919',lw=2.2,ls=(0,(5,3)),zorder=5)); 
    if n=='Riaza': a.text(x0+350,y1-1000,'2.ª  '+n,fontsize=12,weight='bold',color='#191919',zorder=7,bbox=dict(fc='white',ec='none',pad=2.5,alpha=.93))
    else: a.text(x1-350,y0+350,'1.ª  '+n,fontsize=12,weight='bold',color='#191919',ha='right',zorder=7,bbox=dict(fc='white',ec='none',pad=2.5,alpha=.93))
for n,lo,la in(('Riaza',-3.478,41.277),('Cantalojas',-3.245,41.235),('Galve de Sorbe',-3.178,41.222),('Condemios de Arriba',-3.124,41.217),('Campisábalos',-3.142,41.274),('Riofrío de Riaza',-3.446,41.236),('Majaelrayo',-3.300,41.114)):
    x,y=c(lo,la); a.plot(x,y,'o',ms=5,mfc='#191919',mec='white',mew=1.2,zorder=6); a.text(x+350,y+250,n,fontsize=9.5,color='#191919',zorder=6,bbox=dict(fc='white',ec='none',pad=1,alpha=.78))
x,y=c(-3.352,41.222); a.text(x,y,'Hayedo de\nTejera Negra',fontsize=10,weight='bold',ha='center',va='center',color='#191919',zorder=6,bbox=dict(fc='white',ec='none',pad=2,alpha=.88))
B=dict(fc='white',ec='none',pad=2,alpha=.85); a.text(449500,4552300,'MADRID\n(ya la tenemos)',fontsize=10,color='#444444'); a.text(494500,4551000,'GUADALAJARA',fontsize=10,color='#444444',ha='center',bbox=B,zorder=6); a.text(450000,4578500,'SEGOVIA',fontsize=10,color='#444444',bbox=B,zorder=6); a.text(493500,4578500,'SORIA',fontsize=10,color='#444444',bbox=B,zorder=6)
a.plot([457500,462500],[4551100,4551100],color='#191919',lw=3,zorder=7); a.text(460000,4551400,'5 km',ha='center',va='bottom',fontsize=10,bbox=B,zorder=7)
a.set_xlim(449000,497500); a.set_ylim(4550300,4580000); a.set_xticks([]); a.set_yticks([]); [v.set_visible(False) for v in a.spines.values()]
f.suptitle('Dónde se sabe qué permiso hace falta para coger setas',x=.035,y=.985,ha='left',fontsize=15,weight='bold',color='#191919'); f.text(.035,.935,'Solo se colorea el bosque. Límites de datos abiertos; el de Tejera Negra es provisional y más grande que el real.',fontsize=10.5,color='#666666')
f.legend(handles=[Patch(fc=col[1],label='Con permiso (5 € al día)'),Patch(fc=col[2],label='Libre hasta 5 kg, si no hay cartel'),Patch(fc=col[3],ec='#7d1415',hatch='////',label='Prohibido'),Patch(fc=col[4],ec='#6d6d68',hatch='....',label='Sin aclarar')],loc='lower center',ncol=4,frameon=False,fontsize=11,bbox_to_anchor=(.5,.005)); f.subplots_adjust(left=.03,right=.97,top=.91,bottom=.06); f.savefig('ayllon.png')  # se reduce a 64 colores antes de guardarlo en docs

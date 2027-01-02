"""Encaja el mapa de la guía del recolector de Albarracín con los montes públicos del Ministerio: escala y posición que más los hacen coincidir.

En la carpeta de trabajo hacen falta: m-2.png (página 2 de la guía a 90 puntos, que no se guarda aquí porque es suya), montes.json (propiedad_montes_2025)
y geo.npy (primer encaje a ojo, con seis pueblos). Escribe geo2.npy.
"""
import json,numpy as np
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.optimize import minimize
from scipy.ndimage import uniform_filter,binary_opening,binary_closing
import colorsys
im=np.asarray(Image.open('m-2.png').convert('RGB')).astype(int); H,W=im.shape[:2]; f=W/1500
leg={'El Puerto':(537,913),'El Rodeno':(537,932),'Muelas Meridionales':(537,952),'Muelas Centrales':(537,971),'Muelas Occidentales':(537,990),'San Ginés':(537,1010)}
N=list(leg); C=np.array([np.median(im[int(b*f)-2:int(b*f)+3,int(a*f)-4:int(a*f)+5].reshape(-1,3),0) for a,b in leg.values()]); print(dict(zip(N,C.tolist())))
fondo=np.array([[200,168,154],[184,156,145],[150,125,115],[220,190,180],[225,205,195],[168,140,130]])
q=im/np.maximum(im.sum(2,keepdims=True),1); cq=C/C.sum(1,keepdims=True)
d=np.stack([np.abs(q-c).sum(2) for c in cq]); k=d.argmin(0); Z=np.where(d.min(0)<.045,k+1,0)
Z[:, :int(320*f)]=0; Z[int(880*f):, :int(648*f)]=0; Z[:int(30*f)]=0; Z[:,int(1290*f):]=0
# el Rodeno (verde) y el fondo verde del este se parecen: solo dentro de la comarca
for i in range(1,7):
    m=binary_closing(binary_opening(Z==i,np.ones((3,3))),np.ones((7,7))); Z[(Z==i)&~m]=0; Z[m&(Z==0)]=i
Image.fromarray((np.vstack([[255,255,255],C]).astype('uint8'))[Z]).resize((1000,int(1000*H/W))).save('z.png')
M=[g for g in json.load(open('montes.json'))['features'] if g.get('geometry') and g['properties']['es_mup'] and 'Teruel' in str(g['properties']['list_nombres_nuts3'])]
s=np.load('geo.npy'); paso=4; z=Z[::paso,::paso]>0; h,w=z.shape
def tr(p): return Affine(p[0]*paso,0,p[2],0,-p[1]*paso,p[3])
def capa(p): return rasterize([(g['geometry'],1) for g in M],out_shape=(h,w),transform=tr(p),fill=0,dtype='uint8')>0
def coste(u):
    p=[s[0]*(1+u[0]/100),s[1]*(1+u[1]/100),s[2]+u[2]*100,s[3]+u[3]*100]; m=capa(p); return -(z&m).sum()/z.sum()
best=min(((coste([0,0,a,b]),a,b) for a in range(-12,13,3) for b in range(-12,13,3))); print('inicio',best)
r=minimize(coste,[0,0,best[1],best[2]],method='Nelder-Mead',options=dict(initial_simplex=np.array([[0,0,best[1],best[2]],[1.5,0,best[1],best[2]],[0,1.5,best[1],best[2]],[0,0,best[1]+3,best[2]],[0,0,best[1],best[2]+3]]),maxiter=130)); u=r.x; print('ajuste',u,r.fun)
p=[s[0]*(1+u[0]/100),s[1]*(1+u[1]/100),s[2]+u[2]*100,s[3]+u[3]*100]; np.save('geo2.npy',p)
T=Affine(p[0],0,p[2],0,-p[1],p[3]); ha=p[0]*p[1]/1e4; fila=[]
for g in M:
    m=rasterize([(g['geometry'],1)],out_shape=(H,W),transform=T,fill=0,dtype='uint8')>0; n=m.sum()
    if n<15: continue
    c=np.bincount(Z[m],minlength=7); den=c[1:].sum()/n
    if den>.15: fila.append((int(g['properties']['cmup']),g['properties']['monte'],g['properties']['titular'],round(n*ha),round(100*den),N[int(c[1:].argmax())]))
print('pintado en el mapa',round((Z>0).sum()*ha),'ha;',{N[i-1]:round((Z==i).sum()*ha) for i in range(1,7)})
for x in sorted(fila,key=lambda t:-t[4]): print(x)
b=[x for x in fila if x[4]>=60]; print(len(b),'montes con 60 % o más;',sum(x[3] for x in b),'ha')
json.dump(fila,open('casados.json','w'),ensure_ascii=False)

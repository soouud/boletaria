"""Con el mapa ya encajado (a1), cuánto de cada monte está pintado. 40 montes pasan del 60 %; el siguiente se queda en el 34 %."""
import json,numpy as np
from collections import defaultdict
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.ndimage import binary_opening,binary_closing
im=np.asarray(Image.open('m-2.png').convert('RGB')).astype(int); H,W=im.shape[:2]; f=W/1500
# puntos del mapa dentro de cada cuartel (coordenadas de la imagen de 1500 px) y su color en la leyenda
pts={'El Puerto':[(560,210),(640,420),(537,913),(590,360),(800,470)],'El Rodeno':[(1030,590),(537,932),(1100,830),(1165,700)],'Muelas Meridionales':[(537,952),(890,890),(1020,850)],
     'Muelas Centrales':[(650,620),(600,690),(720,620),(537,971),(740,860),(620,660)],'Muelas Occidentales':[(537,990),(400,620),(620,500)],'San Ginés':[(537,1010)]}
N=list(pts); q=im/np.maximum(im.sum(2,keepdims=True),1); D=[]
for k in N:
    cs=[np.median(im[int(b*f)-2:int(b*f)+3,int(a*f)-2:int(a*f)+3].reshape(-1,3),0) for a,b in pts[k]]; print(k,[c.astype(int).tolist() for c in cs]); D.append(np.min([np.abs(q-c/c.sum()).sum(2) for c in cs],0))
fondo=[(930,620),(560,560),(820,300),(950,180),(1190,800),(850,640),(700,120),(1230,560),(1210,420),(1100,330),(1150,830),(900,920),(620,410),(500,430),(740,440),(1000,760),(1180,560),(1100,160)]
cf=[np.median(im[int(b*f)-4:int(b*f)+5,int(a*f)-4:int(a*f)+5].reshape(-1,3),0) for a,b in fondo]; print('fondo',[c.astype(int).tolist() for c in cf])
B=np.min([np.abs(q-c/c.sum()).sum(2) for c in cf],0)
D=np.array(D); Z=np.where((D.min(0)<.05)&(D.min(0)<B),D.argmin(0)+1,0)
Z[:, :int(320*f)]=0; Z[int(880*f):, :int(648*f)]=0; Z[:int(30*f)]=0; Z[:,int(1262*f):]=0
L=np.zeros_like(Z)
for i in range(1,7):
    m=binary_closing(binary_opening(Z==i,np.ones((3,3))),np.ones((9,9))); L[m&(L==0)]=i
cols=np.array([[255,255,255],[109,162,160],[120,190,120],[246,235,148],[236,143,76],[69,70,103],[127,20,103]],'uint8'); Image.fromarray(cols[L]).resize((1000,int(1000*H/W)),0).save('z.png')
p=np.load('geo2.npy'); T=Affine(p[0],0,p[2],0,-p[1],p[3]); ha=p[0]*p[1]/1e4
G=defaultdict(list); nom={}
for g in json.load(open('montes.json'))['features']:
    q=g['properties']
    if g.get('geometry') and q['es_mup'] and 'Teruel' in str(q['list_nombres_nuts3']): G[int(q['cmup'])].append(g['geometry']); nom[int(q['cmup'])]=(q['monte'],q['titular'])
U=np.zeros((H,W),bool); F=[]
for n,gs in G.items():
    m=rasterize([(x,1) for x in gs],out_shape=(H,W),transform=T,fill=0,dtype='uint8')>0; k=m.sum()
    if k<15: continue
    c=np.bincount(L[m],minlength=7); d=c[1:].sum()/k
    if d>.12: F.append((n,*nom[n],round(k*ha),round(100*d),N[int(c[1:].argmax())])); U|=m if d>.4 else False
print({N[i-1]:round((L==i).sum()*ha) for i in range(1,7)}); F.sort(key=lambda t:-t[4])
for x in F: print(x)
b=[x for x in F if x[4]>=40]; print(len(b),'montes con 40 % o más;',sum(x[3] for x in b),'ha; dueños',len({x[2] for x in b}))
print('pintado fuera de esos montes, ha:',{N[i-1]:round(((L==i)&~U).sum()*ha) for i in range(1,7)}); json.dump(F,open('casados.json','w'),ensure_ascii=False)

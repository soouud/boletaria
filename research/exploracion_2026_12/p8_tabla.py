# Tabla de aprendizaje: cada cita con sus días de comparación (gente en el campo) y con otros años
import rutas
from base import *; import time; t0=time.time(); rng=np.random.default_rng(11)
R=json.load(open('citas.json')); EF=json.load(open('esf.json')); D=dem(); print('relieve',round(time.time()-t0),flush=True)
last=(date(2026,12,10)-D0).days; k2=lambda r:f"{round(r['lat']*2)/2},{round(r['lon']*2)/2},{r['iso'][:4]}"
def ctrl(q,r,n):
    e=EF[q].get(k2(r)); 
    if not e: return None
    d=[(di(k),v) for k,v in e.items() if abs(di(k)-di(r['iso']))>3 and di(k)<=last and k[5:]!='01-01']
    if len(d)<8: return None
    i,w=map(np.array,zip(*d)); return rng.choice(i,n,p=w/w.sum())
S=[]
for r in R:
    r['i']=di(r['iso']); r['obj']=r['g'] in SP; r['y']=int(r['iso'][:4])
    if r['i']>last or r['i']<400 or (not r['obj'] and r['sp'] in SP): continue
    r['Dp']=ctrl('plantas',r,30 if r['obj'] else 8); r['Ds']=ctrl('setas',r,30) if r['obj'] else None
    if r['obj']:
        dy=date.fromisoformat(r['iso']).timetuple().tm_yday; r['A']=np.array([i for y in range(2010,2027) if y!=r['y'] for o in(-7,0,7) for i in[(date(y,1,1)-D0).days+dy-1+o] if 400<=i<=last])
    if r['Dp'] is not None or r['obj']: S.append(r)
# de las citas de ayuda, una muestra: 9.000
H=[r for r in S if not r['obj']]; O=[r for r in S if r['obj']]; H=[H[i] for i in rng.permutation(len(H))[:9000]]; S=O+H
cells=sorted({gc(r['lat'],r['lon']) for r in S}); ci={c:i for i,c in enumerate(cells)}; lat=np.array([36+c[0]*.25 for c in cells])
W=carga(cells); print('tiempo',W['P'].shape,'huecos',{k:round(float(np.isnan(v[:,:last]).mean()),4) for k,v in W.items()},round(time.time()-t0),flush=True)
F=señales(W,lat); names=list(F); print('señales',len(names),round(time.time()-t0),flush=True)
tn,_=normal(W['T']); pn,_=normal(roll(W['P'],30)); Z={}
for k in RAR: m,s=normal(F[k]); Z[k]=((F[k]-m[:,doy])/(s[:,doy]+1e-3)).astype(np.float32)
print('rarezas',round(time.time()-t0),flush=True)
elc=np.empty(len(cells)); 
for i,c in enumerate(cells):  # altitud media de la celda del tiempo
    la,lo=36+c[0]*.25,-10+c[1]*.25; v=[topo(D,la+a,lo+b)[0] for a in(-.1,-.05,0,.05,.1) for b in(-.1,-.05,0,.05,.1)]; elc[i]=np.nanmean(v)
med=verdor(np.array([[r['lat'],r['lon']] for r in S])); TOP=['alt','pend','umbria','este','cresta','rugoso']
G=np.array([topo(D,r['lat'],r['lon']) for r in S],np.float32); V=np.array([med(p,di(f"{r['y']-1}-05-01"),di(f"{r['y']-1}-10-15")) for p,r in enumerate(S)],np.float32); print('verdor',np.isnan(V).mean(),round(time.time()-t0),flush=True)
TT=[k for k in names if k.startswith(('temp','max','min','suelo 10'))]; COL=['temp normal','lluvia normal']+[n for n in names if n!='_temp20']+['r '+k for k in RAR]+['verdor reciente','verdor año anterior']+TOP+['lat','lon']+SP+['doy']
def filas(p,r,idx):
    c=ci[gc(r['lat'],r['lon'])]; dz=-.0065*((G[p,0] if np.isfinite(G[p,0]) else elc[c])-elc[c]); d=doy[idx]; o=[tn[c,d]+dz,pn[c,d]/50]
    for n in names:
        if n=='_temp20': continue
        x=F[n][c,idx]; o.append(x+dz if n in TT else x)
    o+=[Z[k][c,idx] for k in RAR]; o.append(np.array([med(p,i-35,i) for i in idx])); o.append(np.full(len(idx),V[p]))
    o+=[np.full(len(idx),v) for v in G[p]]+[np.full(len(idx),r['lat']),np.full(len(idx),r['lon'])]+[np.full(len(idx),float(r['g']==s)) for s in SP]+[d]
    return np.stack(o,1).astype(np.float32)
X=[];st=[];tp=[];yy=[]
for p,r in enumerate(S):
    for q in('Dp','Ds','A'):
        if r.get(q) is None: continue
        idx=np.array([r['i'],*r[q]]); X.append(filas(p,r,idx)); st+= [p]*len(idx); tp+=[q]*len(idx); yy+=[1]+[0]*(len(idx)-1)
    if p%3000==0: print(p,round(time.time()-t0),flush=True)
M=[dict(g=r['g'],obj=r['obj'],iso=r['iso'],y=r['y'],lat=r['lat'],lon=r['lon'],c=r['c'],unc=r['unc'],lic=r['lic'],centro=bool(40<=r['lat']<=42.6 and -7<=r['lon']<=-1.6 and r['c']=='ES')) for r in S]
np.savez('tabla.npz',X=np.concatenate(X),st=np.array(st),tp=np.array(tp),y=np.array(yy,np.int8),col=np.array(COL)); json.dump(M,open('meta.json','w')); print('hecho',np.concatenate(X).shape,round(time.time()-t0))

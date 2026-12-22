# Tabla de aprendizaje: cada cita con sus días de comparación (gente en el campo) y con otros años
import rutas
from am import *; import time; t0=time.time(); rng=np.random.default_rng(11)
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
S=[r for r in S if r['obj']]; full=S; S=[r for r in S if r['c']=='ES']; sid=[p for p,r in enumerate(full) if r['c']=='ES']
cells=sorted({gc(r['lat'],r['lon']) for r in S}); ci={c:i for i,c in enumerate(cells)}; lat=np.array([36+c[0]*.25 for c in cells])
G=np.array([topo(D,r['lat'],r['lon']) for r in S],np.float32)
W=carga(cells); print('tiempo',W['P'].shape,'huecos',{k:round(float(np.isnan(v[:,:last]).mean()),4) for k,v in W.items()},round(time.time()-t0),flush=True)
elc=np.empty(len(cells))
for i,c in enumerate(cells):
    la,lo=36+c[0]*.25,-10+c[1]*.25; elc[i]=np.nanmean([topo(D,la+a,lo+b)[0] for a in(-.1,-.05,0,.05,.1) for b in(-.1,-.05,0,.05,.1)])
M=monta(); cl=np.array([ci[gc(r['lat'],r['lon'])] for r in S]); alt=np.where(np.isfinite(G[:,0]),G[:,0],elc[cl]); dz=(-.0065*(alt-elc[cl]))[:,None]
W={k:v[cl].copy() for k,v in W.items()}; lat=np.array([r['lat'] for r in S])
for k in('T','TN','TX','TD'): W[k]+=dz
era={k:W[k].copy() for k in('P','T','TN','TX')}; km=[]; cob=[]
for p,r in enumerate(S):
    a=rellena(M,r['lat'],r['lon'],alt[p]); km.append(a['km']); 
    for k,v in(('P','prec'),('T','tmed'),('TN','tmin'),('TX','tmax')): ok=np.isfinite(a[v]); W[k][p]=np.where(ok,a[v],W[k][p]); 
    cob.append(np.isfinite(a['prec'][400:last]).mean())
print('estación más cercana, km: mediana',np.nanmedian(km),'días con lluvia medida',np.mean(cob),round(time.time()-t0),flush=True)
np.savez('puntos.npz',**{f'era_{k}':v for k,v in era.items()},**{f'am_{k}':W[k] for k in era},ST=W['ST'],SM=W['S1'],lat=lat,sid=np.array(sid),km=np.array(km))
F=señales(W,lat); names=list(F); print('señales',len(names),round(time.time()-t0),flush=True)
tn,_=normal(W['T']); pn,_=normal(roll(W['P'],30)); Z={}
for k in RAR: m,s=normal(F[k]); Z[k]=((F[k]-m[:,doy])/(s[:,doy]+1e-3)).astype(np.float32)
print('rarezas',round(time.time()-t0),flush=True)
med=verdor(np.array([[r['lat'],r['lon']] for r in S])); TOP=['alt','pend','umbria','este','cresta','rugoso']
V=np.array([med(p,di(f"{r['y']-1}-05-01"),di(f"{r['y']-1}-10-15")) for p,r in enumerate(S)],np.float32); print('verdor',np.isnan(V).mean(),round(time.time()-t0),flush=True)
TT=[k for k in names if k.startswith(('temp','max','min','suelo 10'))]; COL=['temp normal','lluvia normal']+[n for n in names if n!='_temp20']+['r '+k for k in RAR]+['verdor reciente','verdor año anterior']+TOP+['lat','lon']+SP+['doy']
def filas(p,r,idx):
    c=p; dz=0.; d=doy[idx]; o=[tn[c,d]+dz,pn[c,d]/50]
    for n in names:
        if n=='_temp20': continue
        x=F[n][c,idx]; o.append(x+dz if n in TT else x)
    o+=[Z[k][c,idx] for k in RAR]; o.append(np.array([med(p,i-35,i) for i in idx])); o.append(np.full(len(idx),V[p]))
    o+=[np.full(len(idx),v) for v in G[p]]+[np.full(len(idx),r['lat']),np.full(len(idx),r['lon'])]+[np.full(len(idx),float(r['g']==s)) for s in SP]+[d]
    return np.stack(o,1).astype(np.float32)
X=[];st=[];tp=[];yy=[];II=[]
for p,r in enumerate(S):
    for q in('Dp','Ds','A'):
        if r.get(q) is None: continue
        idx=np.array([r['i'],*r[q]]); X.append(filas(p,r,idx)); II.append(idx); st+= [sid[p]]*len(idx); tp+=[q]*len(idx); yy+=[1]+[0]*(len(idx)-1)
    if p%3000==0: print(p,round(time.time()-t0),flush=True)
np.savez('tabla_am.npz',X=np.concatenate(X),st=np.array(st),tp=np.array(tp),y=np.array(yy,np.int8),i=np.concatenate(II),col=np.array(COL)); print('hecho',np.concatenate(X).shape,round(time.time()-t0))

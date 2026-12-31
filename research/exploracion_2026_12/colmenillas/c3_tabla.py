from com import *; import time; t0=time.time();
cwd=S+'mor'; os.chdir(cwd)
import importlib.util
# base.py importa rutas (cambia de carpeta): se cargan solo las funciones que hacen falta
import train_shadow_model as ts; from boletus_madrid.model import shadow as sh; import run_honest_validation as hv; import glob,math
R=json.load(open('citas_setas.json')); EF=json.load(open('esf.json')); rng=np.random.default_rng(5)
k2=lambda r:f"{round(r['lat']*2)/2},{round(r['lon']*2)/2},{r['iso'][:4]}"
def ctrl(q,r,n=30):
    e=EF[q].get(k2(r)) or {}; d=[(di(k),v) for k,v in e.items() if abs(di(k)-di(r['iso']))>3 and di(k)<=LAST and k[5:]!='01-01']
    if len(d)<8: return None
    i,w=map(np.array,zip(*d)); return rng.choice(i,n,p=w/w.sum())
rows=[]; M=[]
for r in R:
    i=di(r['iso']); y=int(r['iso'][:4])
    if i>LAST or i<400: continue
    dy=date.fromisoformat(r['iso']).timetuple().tm_yday
    q=dict(Dp=ctrl('plantas',r),Ds=ctrl('setas',r),A=np.array([j for a in range(2010,2027) if a!=y for o in(-7,0,7) for j in[(date(a,1,1)-D0).days+dy-1+o] if 400<=j<=LAST]))
    s=len(M); r['y']=y; r['centro']=bool(40<=r['lat']<=42.6 and -7<=r['lon']<=-1.6 and r['c']=='ES'); M.append(r)
    for t,v in q.items():
        if v is not None: rows.append((s,t,np.r_[i,v]))
cells=sorted({gc(r['lat'],r['lon']) for r in M}); ci={c:k for k,c in enumerate(cells)}; ix=np.array(cells)
W={}
for k,ch,v in(('p',1,('P',)),('t',3,('T','TN','TX')),('sm1',1,('S1',)),('st2',1,('ST',))):
    A=np.full((ch,len(cells),N),np.nan,np.float32); E0=(D0-date(1970,1,1)).days
    for f in glob.glob(f'era/{k}_*.npy'):
        d=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[:,ix[:,0],ix[:,1]]; n=a.shape[2]; s=max(0,-d); e=min(n,N-d)
        if e>s: b=a[:,:,s:e]; ds=A[:,:,d+s:d+e]; ok=np.isfinite(b); ds[ok]=b[ok]
    W.update({q:np.nan_to_num(A[j]) for j,q in enumerate(v)})
print('tiempo',W['P'].shape,round(time.time()-t0),flush=True)
D=ts._dem(); elc=np.array([np.nanmean([ts._topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) for c in cells]); alt=np.array([ts._topo(D,r['lat'],r['lon'])[0] for r in M])
for r,a in zip(M,alt): r['alt']=None if np.isnan(a) else float(a)
by={}
for q in rows: by.setdefault(q[0],[]).append(q)
GD=[];X=[];st=[];tp=[];yy=[];idx=[];B=[]; ns=len(M); flat=np.zeros(366)
from numpy.lib.stride_tricks import sliding_window_view as sw
for a0 in range(0,ns,200):
    ss=range(a0,min(ns,a0+200)); c=np.array([ci[gc(M[s]['lat'],M[s]['lon'])] for s in ss]); dz=np.array([-.0065*((alt[s] if np.isfinite(alt[s]) else elc[k])-elc[k]) for s,k in zip(ss,c)])[:,None]
    P,T,TN,TX=W['P'][c],W['T'][c]+dz,W['TN'][c]+dz,W['TX'][c]+dz; sig=sh.compute_signals(P,T,TN); nor=sh.normals(sig,DOY)
    for n,s in enumerate(ss):
        I=np.concatenate([q[2] for q in by[s]]); X.append(sh.build_features({k:v[n] for k,v in sig.items()},{k:v[n] for k,v in nor.items()},flat,I,DOY).astype(np.float32))
        cu=np.r_[0,np.cumsum(np.maximum(np.nan_to_num(W['ST'][c[n]]+dz[n]),0))]; GD.append((cu[I+1]-cu[I-DOY[I]+1]).astype(np.float32)); et=hv._hargreaves(T[n],TN[n],TX[n],M[s]['lat'],DOY); soil=W['ST'][c[n]]+dz[n]
        rain=sw(P[n],46)[I-45][:,::-1]  # columna k = hace k días
        sl=sw(soil,5)[I-4]; B.append(np.c_[rain,sl.mean(1),sl.min(1),W['S1'][c[n]][I],sw(et,7)[I-6].mean(1),soil[I],TN[n][I]].astype(np.float32))
        for _,t,v in by[s]: st+=[s]*len(v); tp+=[t]*len(v); yy+=[1]+[0]*(len(v)-1); idx+=v.tolist()
np.savez('tabla.npz',gd=np.concatenate(GD),X=np.concatenate(X),B=np.concatenate(B),st=np.array(st),tp=np.array(tp),y=np.array(yy,np.int8),i=np.array(idx)); json.dump(M,open('meta.json','w')); print(len(st),len(M),round(time.time()-t0))

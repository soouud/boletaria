import rutas
from comarca import *; from concurrent.futures import ProcessPoolExecutor; import time
rng=np.random.default_rng(4); S=[i for i in range(len(M['lat'])) if M['alt'][i]>=700 and lar[i]>.6 and M['lat'][i]>37]
C=[]
for i in S:
    for a in rng.uniform(0,2*np.pi,2):
        q=rng.uniform(4,10); C.append((i,M['lat'][i]+q*np.cos(a)/111.2,M['lon'][i]+q*np.sin(a)/111.2/np.cos(np.radians(M['lat'][i]))))
cells=sorted({gc(c[1],c[2]) for c in C}); ci={c:n for n,c in enumerate(cells)}
W=carga(cells); D0m=None
VAR={'p2':dict(p=2),'p1.5':dict(p=1.5),'p1':dict(p=1),'p1 k8':dict(p=1,k=8),'p2 pv60':dict(p=2,pv=60)}
def uno(c):
    i,la,lo=c; d=dist(la,lo,M['lat'],M['lon']); cand=[j for j in np.where((d<=45)&(lar>.6))[0] if j!=i]
    if len(cand)<3: return None
    e=np.hypot(d,np.abs(M['alt']-M['alt'][i])/1000*30); r=min(cand,key=lambda j:e[j]); ze=M['alt'][r]; n=ci[gc(la,lo)]
    q=36+cells[n][0]*.25,-10+cells[n][1]*.25; el=ELC[n]
    b=dict(prec=W['P'][n].astype(float),tmed=W['T'][n]-.0065*(ze-el),tmin=W['TN'][n]-.0065*(ze-el)); una={v:M[v][r].astype(float) for v in('prec','tmed','tmin')}; z=M['alt'][i]; ref=punto(una,ze,z); L={'una':ref,'era':punto(b,ze,z)}
    for k,a in VAR.items():
        m=mezcla(cand,la,lo,ze,**a); L[k]=punto(m,ze,z)
        if k in('p2','p1','p1 k8'):
            for w in(.2,.35,.5): L[f'{k}+modelo{w}']=punto({v:np.where(np.isfinite(m[v]),(1-w)*m[v]+w*b[v],b[v]) for v in b},ze,z)
    return i,float(d[r]),z,abs(ze-z),{k:err(x,i,ref) for k,x in L.items()}
ELC=None
if __name__=='__main__' or True:
    D=dem(); ELC=np.array([np.nanmean([topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) if any(np.isfinite(topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0]) for a in(-.1,0,.1) for b in(-.1,0,.1)) else np.nan for c in cells])
if __name__=='__main__':
    t=time.time()
    with ProcessPoolExecutor(4) as ex: R=[r for r in ex.map(uno,C,chunksize=8) if r and np.isfinite(r[4]['era']).all() and np.isfinite(r[4]['una']).all()]
    import pickle; pickle.dump(R,open('fict.pkl','wb')); km=np.array([r[1] for r in R])
    for t0,m in(('todas',km>0),('referencia a menos de 12 km',km<12),('referencia a más de 12 km',km>=12)):
        ix=np.where(m)[0]; u=np.array([R[j][4]['una'] for j in ix]); print(f'\n{t0}: {len(ix)} casos, {len({R[j][0] for j in ix})} estaciones escondidas')
        for k in R[0][4]: v=np.array([R[j][4][k] for j in ix]); print(f'  {k:18s} lluvia30 {v[:,0].mean():.1f} media {v[:,1].mean():.2f} mínima {v[:,2].mean():.2f} | gana a una sola en {(v<u).mean(0).round(2)}')
    print(round(time.time()-t),'s')

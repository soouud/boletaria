# Versión 2: aprende de las cosechas dejando siempre un año fuera. Reglas en docs/knowledge/meteo/MODELO_CONGELADO.md
import rutas
import json,numpy as np,sys,time; from scipy.optimize import least_squares; from scipy.stats import spearmanr; from concurrent.futures import ProcessPoolExecutor
z=np.load('v2_dias.npz'); X=z['x']; Y=z['y']; W=z['s']; C=json.load(open('cosechas_cesefor.json')); A={int(k):v for k,v in C['anios'].items()}; S={int(y):{int(k):v for k,v in d.items()} for y,d in C['semanas'].items()}
VAR={'v1+agua':(0,2),'app+agua':(1,2),'v1+app':(0,1),'v1+app+agua':(0,1,2)}; L2=(.03,.3,3.)
mu,sd=X[:,:3].mean(0),X[:,:3].std(0); Q=(X[:,:3]-mu)/sd  # solo tiempo, sin cosechas
IX={y:np.where(Y==y)[0] for y in range(1995,2025)}
def curva(b,v,i): return np.exp(np.clip(b[0]+Q[i][:,v]@b[1:],-20,8))
def ajusta(v,l,ya,ys,A,S):
    IA=[IX[y] for y in ya]; ra=np.sqrt([A[y] for y in ya]); IW=[]
    for y in ys:
        ws=list(S[y]); IW.append(([IX[y][W[IX[y]]==w] for w in ws],np.sqrt([S[y][w] for w in ws])))
    allA=np.concatenate(IA); cA=np.r_[0,np.cumsum([len(i) for i in IA])[:-1]]
    def f(b):
        r=[np.sqrt(np.add.reduceat(curva(b,v,allA),cA))-ra]
        for iw,o in IW: r.append((np.sqrt([curva(b,v,i).sum() for i in iw])-o)/np.sqrt(len(o)))
        return np.r_[np.concatenate(r),np.sqrt(l)*b[1:]]
    return least_squares(f,np.r_[np.log(.25),np.full(len(v),.3)],max_nfev=40).x
def loss(b,v,y,A,S):
    e=(np.sqrt(curva(b,v,IX[y]).sum())-np.sqrt(A[y]))**2 if y in A else 0.
    if y in S: e+=np.mean([(np.sqrt(curva(b,v,IX[y][W[IX[y]]==w]).sum())-np.sqrt(k))**2 for w,k in S[y].items()])
    return e
def fuera(a):  # deja fuera el año y; elige variante y encogimiento solo con los demás (6 partes internas)
    y,A,S=a; ta=[k for k in A if k!=y]; ts=[k for k in S if k!=y]; al=sorted(set(ta)|set(ts)); part={k:i%6 for i,k in enumerate(np.random.default_rng(y).permutation(al))}; best=None
    for n,v in VAR.items():
        for l in L2:
            e=0.
            for p in range(6):
                b=ajusta(v,l,[k for k in ta if part[k]!=p],[k for k in ts if part[k]!=p],A,S); e+=sum(loss(b,v,k,A,S) for k in al if part[k]==p)
            if best is None or e<best[0]: best=(e,n,l)
    v=VAR[best[1]]; b=ajusta(v,best[2],ta,ts,A,S); c=curva(b,v,IX[y]); w={k:float(c[W[IX[y]]==k].sum()) for k in S.get(y,{})}
    return y,float(c.sum()),w,best[1],best[2],b.tolist()
def notas(R,A,S):
    an=[r for r in R if r[0] in A]; se=[r for r in R if r[0] in S]; return spearmanr([r[1] for r in an],[A[r[0]] for r in an])[0],float(np.mean([np.nan_to_num(spearmanr(list(r[2].values()),list(S[r[0]].values()))[0]) for r in se]))
if __name__=='__main__':
    t=time.time(); ys=sorted(set(A)|set(S))
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(fuera,[(y,A,S) for y in ys]))
    json.dump(R,open('v2_loyo.json','w')); a,s=notas(R,A,S); o=np.array([A[y] for y in A]); ag=lambda c:np.array([X[IX[y],c].mean() for y in A]); print('LOYO v2: años',round(a,3),'semanas',round(s,3),round(time.time()-t),'s')
    riv={'v1':ag(0),'app':ag(1),'lluvia 15ago-31oct':z['p'][:28]}; pv=np.array([r[1] for r in R if r[0] in A]); rng=np.random.default_rng(1); I=rng.integers(0,28,(5000,28))
    for k,v in riv.items(): d=[spearmanr(pv[i],o[i])[0]-spearmanr(v[i],o[i])[0] for i in I]; print('  ',k,round(spearmanr(v,o)[0],3),'| v2 menos',k,round(a-spearmanr(v,o)[0],3),np.percentile(d,[2.5,97.5]).round(2))
    for c,n in((0,'v1'),(1,'app'),(3,'calendario'),(4,'lluvia45')): print('   semanas',n,round(np.mean([spearmanr([X[IX[y][W[IX[y]]==w],c].mean() for w in S[y]],list(S[y].values()))[0] for y in S]),3))
    print('semanas v2 por año',{r[0]:round(float(np.nan_to_num(spearmanr(list(r[2].values()),list(S[r[0]].values()))[0])),2) for r in R if r[0] in S})
    import collections; print(collections.Counter((r[3],r[4]) for r in R)); rk=lambda v:np.argsort(np.argsort(v)); e=lambda v:np.abs(rk(v)-rk(o)); print('año mejor colocado que con v1:',int((e(pv)<e(riv['v1'])).sum()),'peor',int((e(pv)>e(riv['v1'])).sum()),'| que lluvia:',int((e(pv)<e(riv['lluvia 15ago-31oct'])).sum()),int((e(pv)>e(riv['lluvia 15ago-31oct'])).sum()))
    print('error medio en raíz de kg: v2',round(float(np.mean(np.abs(np.sqrt(pv)-np.sqrt(o)))),2),'| decir siempre la media',round(float(np.mean([abs(np.mean(np.sqrt(np.delete(o,i)))-np.sqrt(o[i])) for i in range(28)])),2))

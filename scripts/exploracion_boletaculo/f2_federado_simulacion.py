# Aprendizaje federado simulado. Nada personal sale de cada «usuario» salvo 8 números recortados
import rutas,sys
import numpy as np,json,time; from concurrent.futures import ProcessPoolExecutor; from boletus_madrid.model import shadow as sh
z=np.load('fed.npz'); d={k:z[k] for k in z.files}; FOLDS=[(2010,2011,2012),(2013,2014),(2015,2016),(2017,2018),(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
C=sh.FEATURES.index; COL=[C('normal_temp'),C('rain30'),C('rain90'),C('rare_rain45'),C('rare_temp20'),C('tmin10')]; K=2+len(COL); CONTROL='control' in sys.argv; W0=np.r_[0.,1.,np.zeros(K-2)] if CONTROL else np.r_[1.,np.zeros(K-1)]  # control: parte solo del calendario
ROND,LR=(5,3.) if 'pocas' in sys.argv else (40,.5); LAM=.01 if CONTROL else .05; DELTA=1e-5
B=np.r_[np.where(d['cited'])[0],len(d['cited'])]; GR=np.c_[B[:-1],B[1:]]; gi=GR[:,0]; gy=d['year'][gi]; gt=d['tp'][gi]; gc_=d['centre'][gi]; gu=d['u'][gi]
def sigma(eps):  # ruido por vuelta para (eps, delta) por usuario con ROND vueltas (cuenta zCDP; sensibilidad = recorte 1)
    l=np.log(1/DELTA); r=(np.sqrt(l+eps)-np.sqrt(l))**2; return np.sqrt(ROND/(2*r))
def datos(k):
    X=np.c_[d['nota'][k],d['cal'][k],d['X'][:,COL]].astype(float); return X
def usuarios(X,k,mu,sd):  # por usuario: diferencias cita - salida sin hallazgo
    held=np.isin(gy,FOLDS[k]); U={}
    for (a,b),h,t,c,u in zip(GR,held,gt,gc_,gu):
        if h or c or t!='Ds': continue
        q=((X[a]-X[a+1:b][:10])/sd); U.setdefault(u,[]).append(q)
    return [np.concatenate(v[:20]) for v in U.values()]  # como mucho 20 salidas con hallazgo por persona
def grad(w,D): p=1/(1+np.exp(np.clip(D@w,-30,30))); return -(p[:,None]*D).mean(0)
def entrena(U,modo,eps,rng,lam=LAM,lr=LR):
    w=W0.copy(); n=len(U); s=sigma(eps) if eps else 0.
    if modo=='central': A=np.concatenate(U); 
    for _ in range(ROND if modo!='central' else 200):
        if modo=='central':
            g=grad(w,A); g[0]*=not CONTROL
        else:
            G=np.array([grad(w,D) for D in U]); G[:,0]*=not CONTROL; G/=np.maximum(1,np.linalg.norm(G,axis=1))[:,None]; g=G.sum(0)+(rng.normal(0,s,K) if eps else 0); g/=n; g[0]*=not CONTROL
        w=w-lr*(g+lam*(w-W0))
    return w
def nota(X,w,sd,k,t,centro):
    v=X/sd@w; o=[]
    for (a,b),y,tt,c in zip(GR,gy,gt,gc_):
        if y in FOLDS[k] and tt==t and c==centro: q=v[a+1:b]; o.append(np.mean((v[a]>q)+.5*(v[a]==q)))
    return o
COND=[('sin aprender',0,None,0),('central',0,None,0)]+[('federado',n,None,s) for n in(25,50,100,200,0) for s in range(1 if n==0 else 6)]+[('federado',n,e,s) for e in(8,3,1) for n in(50,100,200,0) for s in range(6)]
def pliegue(k):
    X=datos(k); sd=X.std(0)+1e-6; U=usuarios(X,k,0,sd); out={}
    for c in COND:
        m,n,e,s=c; rng=np.random.default_rng(1000*k+s); V=U if not n else [U[i] for i in rng.permutation(len(U))[:n]]; w=W0 if m=='sin aprender' else entrena(V,m,e,rng); out[c]={(t,ce):nota(X,w,sd,k,t,ce) for t in('Ds','A') for ce in(True,False)}
    return len(U),out
if __name__=='__main__':
    t0=time.time()
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(pliegue,range(8)))
    print('usuarios por pliegue',[r[0] for r in R],'ruido por vuelta',{e:round(sigma(e),1) for e in(8,3,1)}); J={}
    for m,n,e in dict.fromkeys(c[:3] for c in COND):
        ss=[c[3] for c in COND if c[:3]==(m,n,e)]; l=f"{m:13s} usuarios {n or 'todos':>5} épsilon {e or '-':>3}"
        for t in('Ds','A'):
            for ce in(True,False): v=[np.mean(np.concatenate([r[1][(m,n,e,s)][(t,ce)] for r in R])) for s in ss]; l+=f"  {t}{' centro' if ce else ' resto'} {np.mean(v):.3f}"+(f'±{np.std(v):.3f}' if len(v)>1 else '      '); J.setdefault(f'{m}|{n or "todos"}|{e or "sin ruido"}',{})[f'{t}_{"centro" if ce else "resto"}']=[round(float(np.mean(v)),4),round(float(np.std(v)),4)]
        print(l)
    json.dump(J,open('fed_res.json','w'),indent=1,ensure_ascii=False); print(round(time.time()-t0),'s')

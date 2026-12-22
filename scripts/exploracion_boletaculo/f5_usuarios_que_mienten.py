# Aprendizaje común con usuarios que cambian «encontré» por «no encontré»
# Aprendizaje federado simulado. Nada personal sale de cada «usuario» salvo 8 números recortados
import rutas,sys
import numpy as np,json,time; from concurrent.futures import ProcessPoolExecutor; from boletus_madrid.model import shadow as sh
z=np.load('fed.npz'); d={k:z[k] for k in z.files}; FOLDS=[(2010,2011,2012),(2013,2014),(2015,2016),(2017,2018),(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
C=sh.FEATURES.index; COL=[C('normal_temp'),C('rain30'),C('rain90'),C('rare_rain45'),C('rare_temp20'),C('tmin10')]; K=2+len(COL); W0=np.r_[0.,1.,np.zeros(K-2)]; ROND=5; DELTA=1e-5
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
def entrena(U,modo,eps,rng,lam=.01,lr=3.,mal=0.):
    w=W0.copy(); n=len(U); U=[-D if rng.random()<mal else D for D in U]  # el mentiroso cambia «encontré» por «no encontré»
    for _ in range(ROND):
        G=np.array([grad(w,D) for D in U]); G[:,0]=0
        if modo!='media simple': G/=np.maximum(1e-9,np.linalg.norm(G,axis=1))[:,None] if modo=='tope estricto' else np.maximum(1,np.linalg.norm(G,axis=1))[:,None]
        if modo=='tope + consenso':
            m=np.median(G,0); c=G@m/(np.linalg.norm(G,axis=1)*np.linalg.norm(m)+1e-12); G=G[c>=np.quantile(c,.3)]
        w=w-lr*(G.mean(0)+lam*(w-W0))
    return w
def nota(X,w,sd,k,t,centro):
    v=X/sd@w; o=[]
    for (a,b),y,tt,c in zip(GR,gy,gt,gc_):
        if y in FOLDS[k] and tt==t and c==centro: q=v[a+1:b]; o.append(np.mean((v[a]>q)+.5*(v[a]==q)))
    return o
COND=[(m,p,s) for m in('media simple','tope','tope + consenso') for p in(0,.1,.2,.3,.4) for s in range(4)]
def pliegue(k):
    X=datos(k); sd=X.std(0)+1e-6; U=usuarios(X,k,0,sd); o={}
    for m,p,s in COND: w=entrena(U,m,None,np.random.default_rng(100*k+s),mal=p); o[m,p,s]={t:nota(X,w,sd,k,t,True)+nota(X,w,sd,k,t,False) for t in('Ds','A')}
    return o
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(pliegue,range(8)))
    J={}
    for m in('media simple','tope','tope + consenso'):
        for p in(0,.1,.2,.3,.4): v={t:np.mean([np.mean(np.concatenate([r[m,p,s][t] for r in R])) for s in range(4)]) for t in('Ds','A')}; J.setdefault(m,{})[str(p)]={k:round(float(x),3) for k,x in v.items()}
        print(m,J[m])
    json.dump(J,open('fed_mentira.json','w'),indent=1,ensure_ascii=False)

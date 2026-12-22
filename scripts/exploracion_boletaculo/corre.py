import rutas
from exp import *; from concurrent.futures import ProcessPoolExecutor
def modelos(tr,w,te,cal,which):
    """tr/te: filas; devuelve puntuaciones en te por método"""
    A,ca=prep(tr,cal); B,cb=prep(te,cal); yy=y[tr]; s=st[tr]; ws=w[st[tr]]; out={'calendario':cb}
    f=lambda Z,c,cols,sq=(): np.column_stack([c,Z[:,[J[k] for k in cols]],*[Z[:,J[k]]**2 for k in sq]])
    med=np.nanmedian(A,0); Ai=np.where(np.isfinite(A),A,med); Bi=np.where(np.isfinite(B),B,med)
    c1=['temp normal','r lluvia45','r hum S1','lluvia45']
    b=logis(f(Ai,ca,c1,['temp normal']),s,yy,ws,1.); out['sencillo (6 variables)']=f(Bi,cb,c1,['temp normal'])@b
    cols=[c for c in MET if c not in('alt','pend','umbria','este','cresta','rugoso')]; sd=Ai.std(0)+1e-6; mu=Ai.mean(0); An,Bn=(Ai-mu)/sd,(Bi-mu)/sd
    if 'lin' in which:
        sq=[c for c in cols if c.startswith(('temp','suelo','hum','lluvia','max','min'))]
        b=logis(f(An,ca,cols,sq),s,yy,ws,.003); out['regresión con 60 variables']=f(Bn,cb,cols,sq)@b
    Q=np.column_stack([A,ca]); R=np.column_stack([B,cb]); n0=np.bincount(s)[s]-1; wt=np.where(yy==1,ws,ws/np.maximum(n0,1)); drop=[J['lon'],J['lat'],J['doy']]; Q[:,drop]=0; R[:,drop]=0
    if 'lgb' in which:
        P=[]
        for sem in range(3):
            m=lgb.LGBMClassifier(n_estimators=250,learning_rate=.03,num_leaves=15,min_child_samples=80,subsample=.7,subsample_freq=1,colsample_bytree=.4,reg_lambda=10,n_jobs=1,random_state=sem,verbose=-1).fit(Q,yy,sample_weight=wt); P.append(m.predict(R,raw_score=True))
        out['árboles potenciados (LightGBM)']=np.mean(P,0)
    if 'rf' in which:
        from sklearn.ensemble import ExtraTreesClassifier
        m=ExtraTreesClassifier(200,min_samples_leaf=15,max_features=.3,n_jobs=1,random_state=0).fit(np.column_stack([Ai,ca]),yy,sample_weight=wt); p=m.predict_proba(np.column_stack([Bi,cb]))[:,1]; out['bosque aleatorio']=np.log(p+1e-5)
    if 'mlp' in which:
        from sklearn.neural_network import MLPClassifier
        U=np.column_stack([An[:,[J[c] for c in cols]],(ca-ca.mean())/ca.std()]); V=np.column_stack([Bn[:,[J[c] for c in cols]],(cb-ca.mean())/ca.std()]); P=[]
        # equilibra repitiendo citas, con las mismas filas de comparación
        rp=np.where(yy==1)[0]; sel=np.r_[np.repeat(rp,8),np.where(yy==0)[0]]
        for sem in range(4): m=MLPClassifier((48,24),alpha=3.,learning_rate_init=1e-3,max_iter=25,early_stopping=True,validation_fraction=.1,batch_size=256,random_state=sem).fit(np.clip(U[sel],-4,4),yy[sel]); p=m.predict_proba(np.clip(V,-4,4))[:,1]; P.append(np.log(p+1e-5)-np.log(1-p+1e-5))
        out['red neuronal']=np.mean(P,0)
    r=lambda v:(v-v.mean())/v.std(); k=[a for a in out if a not in('calendario',)]
    if len(k)>=3: out['mezcla de todos']=sum(r(out[a]) for a in k)
    return out
def tarea(t):
    k,ctl,quien,which,frac,seed=t; ano=np.isin(yr,FOLD[k]); r=np.random.default_rng(seed)
    base=~ano&~cen; w=np.ones(len(M))
    if quien=='España': base&=obj&(pais=='ES')
    elif quien=='+ Francia, Italia y Portugal': base&=obj; w[pais!='ES']=.5
    elif quien=='+ otras setas': base&=(obj&(pais=='ES'))|~obj; w[~obj]=.15
    elif quien=='todo': w[pais!='ES']=.5; w[~obj]=.15
    if frac<1: base&=r.random(len(M))<frac
    tr=rows[(tp=='Dp' if ctl!='Ds' else tp==('Ds' if quien in('España','+ Francia, Italia y Portugal') else 'Dp'))&base[st]]
    te0=obj&ano&(pais=='ES'); cal=calendario(base,'Dp' if ctl!='Ds' else 'Ds')
    if ctl=='Ds' and not(quien in('España','+ Francia, Italia y Portugal')): pass
    res={}
    for tipo in ([ctl] if ctl!='AD' else ['Dp','A']):
        te=rows[(tp==tipo)&te0[st]]
        if len(te): res[tipo]={n:met(v,te) for n,v in modelos(tr,w,te,cal,which).items()}
    return t,res
def junta(T):
    R={}
    for t,res in T:
        for tipo,d in res.items():
            for n,o in d.items(): R.setdefault((t[2],t[4],tipo,n),{}).update(o)
    return R
def imprime(R,quien,frac,tipo,ref='calendario'):
    b=R[quien,frac,tipo,ref]; ids=np.array(sorted(b)); r=np.array([b[i] for i in ids])
    for n in [k[3] for k in R if k[:3]==(quien,frac,tipo)]:
        o=R[quien,frac,tipo,n]; v=np.array([o[i] for i in ids]); l=f'  {n:34s}'
        for nm,m in(('resto',~cen[ids]),('centro',cen[ids])):
            a=boot(v[m],yr[ids][m]); d=boot(v[m],yr[ids][m],r[m]); l+=f' | {nm} {a[0]:.3f} [{a[1]:.3f}-{a[2]:.3f}] dif {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}]'
        print(l)

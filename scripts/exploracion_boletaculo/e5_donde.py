# ¿Dónde? Cada cita precisa (<=250 m) frente a otras setas micorrícicas citadas a menos de 25 km.
import rutas
from base import *; import collections,lightgbm as lgb,time
from sklearn.linear_model import LogisticRegression
d=json.load(open('donde.json')); T,C=d['T'],d['C']; D=dem()
print('citas',len(T),collections.Counter(t['g'] for t in T),'controles',len(C),'sin mapa',sum(not x['mfe'] for x in T+C))
def cl(m):
    if not m: return None
    return m
cells=sorted({gc(r['lat'],r['lon']) for r in T+C}); ci={c:i for i,c in enumerate(cells)}; W=carga(cells); m0=2191  # clima 2015-2026
TA=np.nanmean(W['T'],1); PA=np.nanmean(W['P'],1)*365.25; PV=np.nanmean(W['P'][:,(doy>=182)&(doy<=273)],1)*92
elc=np.array([np.nanmean([topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) for c in cells])
sps=collections.Counter(x['mfe']['nom_sp1'] for x in T+C if x['mfe']); top=[s for s,_ in sps.most_common(16) if s!='Sin especie arbórea']; ts=collections.Counter(x['mfe']['nom_sp1'] for x in T if x['mfe']); print('árbol en citas de Boletus:',ts.most_common(9)); print('árbol en controles:',collections.Counter(x['mfe']['nom_sp1'] for x in C if x['mfe']).most_common(9))
NM=['alt','pend','umbria','este','cresta','rugoso','temp anual','lluvia anual','lluvia verano','cobertura','altura matorral','cob hierba','edad','ocup1','arbolado']+['sp '+s for s in top]
def f(r):
    c=ci[gc(r['lat'],r['lon'])]; g=topo(D,r['lat'],r['lon']); m=r['mfe'] or {}; al=g[0] if np.isfinite(g[0]) else elc[c]
    v=lambda k:float(m.get(k) or 0); sh=[(m.get('nom_sp1')==s)*max(v('nm_o1'),1)+(m.get('nom_sp2')==s)*max(v('nm_o2'),0) for s in top]
    return g+[TA[c]-.0065*(al-elc[c]),PA[c],PV[c],v('nm_fccarb'),v('nm_hmmat'),v('nm_fccher'),v('id_e1'),v('nm_o1'),float(v('nm_fccarb')>=10)]+sh
XT=np.array([f(r) for r in T],np.float32); XC=np.array([f(r) for r in C],np.float32)
SG=np.array([SP.index(t['g']) for t in T]); 
blk=np.array([hash((int(t['lat']*1.5),int(t['lon']*1.2)))%6 for t in T]); cen=np.array([40<=t['lat']<=42.6 and -7<=t['lon']<=-1.6 for t in T])
# el nivel de la app: árbol según la tabla de cada especie (0-1), simplificado a grupos
import yaml; from boletus_madrid.model.suitability import smooth_trapezoid as tz
PR=yaml.safe_load(open(rutas.RAIZ/'config'/'species_profiles.yaml'))['species']; PR=[PR[k] for k in('edulis','pinophilus','aereus','reticulatus')]
def host(n):
    n=n or ''
    if n.startswith('Pinus'): return 'pinus_sylvestris'   # la app no distingue pinos
    if 'ilex' in n or 'suber' in n: return 'quercus_ilex'
    if n.startswith('Quercus'): return 'quercus_pyrenaica'
    if 'Castanea' in n: return 'castanea_sativa'
    if 'Fagus' in n: return 'fagus_sylvatica'
    return 'pasture_bare'
arb=lambda r,s:PR[s]['preferred_hosts'][host((r['mfe'] or {}).get('nom_sp1'))]
def app(r,x,s):
    p=PR[s]; e=p['elevation_m']; f=p['fcc_percent']; q=p['slope_deg']; v=lambda a:max(float(np.asarray(a).ravel()[0]),1e-6); A=np.array
    return v(arb(r,s))**.30*v(tz(A([x[0]]),e['min'],e['opt_low'],e['opt_high'],e['max']))**.16*v(tz(A([x[9]]),f['min'],f['opt_low'],f['opt_high'],f['max']))**.16*v(tz(A([x[1]]),-1.,0.,q['opt_high'],q['max']))**.08
grupos=[(i,np.array(t['ctrl'])) for i,t in enumerate(T) if len(t['ctrl'])>=5]; print('con comparación',len(grupos),'centro',sum(cen[i] for i,_ in grupos))
def ev(fn):
    o=np.full(len(T),np.nan)
    for i,c in grupos: a,b=fn(i,c); o[i]=np.mean((a>b)+.5*(a==b))
    return o
res={'solo si hay árboles':ev(lambda i,c:(XT[i,NM.index('arbolado')],XC[c,NM.index('arbolado')])),'tabla de árboles (como la app)':ev(lambda i,c:(arb(T[i],SG[i]),np.array([arb(C[k],SG[i]) for k in c]))),'fórmula de sitio de la app*':ev(lambda i,c:(app(T[i],XT[i],SG[i]),np.array([app(C[k],XC[k],SG[i]) for k in c])))}
def cruz(cols,modo):
    o=np.full(len(T),np.nan); j=[NM.index(c) for c in cols]; mu,sd=np.nanmean(XC[:,j],0),np.nanstd(XC[:,j],0)+1e-6; zT=np.nan_to_num((XT[:,j]-mu)/sd); zC=np.nan_to_num((XC[:,j]-mu)/sd)
    q=[k for k,c in enumerate(cols) if c in('alt','temp anual','lluvia anual','cobertura','pend')]; ex=lambda Z:np.c_[Z,Z[:,q]**2]
    zT,zC=ex(zT),ex(zC); p=zT.shape[1]
    for b in range(6):
        tr=[(i,c) for i,c in grupos if blk[i]!=b]; te=[(i,c) for i,c in grupos if blk[i]==b]
        if modo=='lin':  # efecto común más efecto propio de cada especie, encogido
            DD=[];w=[]
            for i,c in tr: q0=zT[i]-zC[c]; e=np.zeros((len(c),p*5)); e[:,:p]=q0; e[:,p*(1+SG[i]):p*(2+SG[i])]=q0*.7; DD.append(e); w+=[1/len(c)]*len(c)
            DD=np.concatenate(DD); w=np.array(w); m=LogisticRegression(C=.05,fit_intercept=False,max_iter=400).fit(np.r_[DD,-DD],np.r_[np.ones(len(DD)),np.zeros(len(DD))],np.r_[w,w]).coef_[0]
            for i,c in te: be=m[:p]+.7*m[p*(1+SG[i]):p*(2+SG[i])]; a,bb=zT[i]@be,zC[c]@be; o[i]=np.mean((a>bb)+.5*(a==bb))
        else:
            R=[];yy=[];w=[]
            for i,c in tr: R.append(np.r_[XT[i,j],np.eye(4)[SG[i]]]); yy.append(1); w.append(1); R+=[np.r_[XC[k,j],np.eye(4)[SG[i]]] for k in c]; yy+=[0]*len(c); w+=[1/len(c)]*len(c)
            ms=[lgb.LGBMClassifier(n_estimators=150,learning_rate=.03,num_leaves=8,min_child_samples=40,subsample=.7,subsample_freq=1,colsample_bytree=.5,reg_lambda=10,random_state=s,verbose=-1,n_jobs=2).fit(np.array(R),yy,sample_weight=w) for s in range(3)]
            for i,c in te: Z=np.array([np.r_[XT[i,j],np.eye(4)[SG[i]]]]+[np.r_[XC[k,j],np.eye(4)[SG[i]]] for k in c]); s=np.mean([m.predict(Z,raw_score=True) for m in ms],0); o[i]=np.mean((s[0]>s[1:])+.5*(s[0]==s[1:]))
    return o
TRE=[c for c in NM if c.startswith('sp ')]+['arbolado']; REL=['alt','pend','umbria','este','cresta','rugoso']; CLI=['temp anual','lluvia anual','lluvia verano']; MAS=['cobertura','altura matorral','cob hierba','edad','ocup1']
if __name__=='__main__':
    t=time.time()
    for n,c in {'especie de árbol, aprendida':TRE,'solo relieve':REL,'solo clima':CLI,'solo estado del bosque':MAS,'árbol + estado del bosque':TRE+MAS,'árbol + relieve':TRE+REL,'árbol + relieve + clima':TRE+REL+CLI,'todo':NM}.items(): res[n]=cruz(c,'lin')
    res['todo, con LightGBM']=cruz(NM,'lgb'); ref=res['fórmula de sitio de la app*']
    r=np.random.default_rng(1); ub=np.array([f"{int(t['lat']*4)},{int(t['lon']*4)}" for t in T])
    def bo(x,b,m):
        k=m&np.isfinite(x); d=x if b is None else x-b; u,iv=np.unique(ub[k],return_inverse=True); S=np.bincount(iv,d[k]); N0=np.bincount(iv); ix=r.integers(0,len(u),(2000,len(u))); return d[k].mean(),*np.percentile(S[ix].sum(1)/N0[ix].sum(1),[2.5,97.5]),k.sum()
    for n,x in res.items():
        a=bo(x,None,np.ones(len(T),bool)); d=bo(x,ref,np.ones(len(T),bool)); c=bo(x,None,cen); e=bo(x,ref,cen); print(f'{n:34s} España {a[0]:.3f} [{a[1]:.3f}-{a[2]:.3f}] dif {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}] | centro {c[0]:.3f} [{c[1]:.3f}-{c[2]:.3f}] n={c[3]} dif {e[0]:+.3f} [{e[1]:+.3f},{e[2]:+.3f}]')
    b=res['todo']; print('por especie (todo / tabla):',{s:(round(float(np.nanmean(b[SG==i])),3),round(float(np.nanmean(ref[SG==i])),3),int((SG==i).sum())) for i,s in enumerate(SP)}); print(round(time.time()-t),'s')

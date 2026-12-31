"""Como a10, sin los días que no tienen humedad del suelo y guardando las piezas de la fórmula por separado. Con `modernas` y con `viejas`."""
from com2 import *; import time
def cargar(v):
    if v: R=[r for r in json.load(open(S+'vie/citas.json')) if r['iso']>='1975']
    else:
        R=[]
        for r in json.load(open(S+'bol2/meta.json')):
            g=r['g'].split()[-1] if isinstance(r['g'],str) else r['g']
            if g in SP and r['c'] in('ES','PT'): R.append(dict(r,g=g))
        R+=[r for r in json.load(open(S+'nc/meta.json')) if r['c'] in('ES','PT')]
    R=[r for r in R if 36<=r['lat']<=44.5 and -10<=r['lon']<=4.5]
    for r in R: r['y']=int(r['iso'][:4]); r['centro']=bool(r['c']=='ES' and 40<=r['lat']<=42.6 and -7<=r['lon']<=-1.6); r['libre']='/by/' in r['lic'] or 'zero' in r['lic']
    return R
def esfuerzo(v):
    if v: return json.load(open(S+'vie/esf.json'))
    a=json.load(open(S+'bol2/esf.json')); b=json.load(open(S+'nc/esf.json')); return {k:{**a[k],**b[k]} for k in('setas','plantas')}
def controles(per,E,r,rng,n=30):
    i=per.di(r['iso']); y=r['y']; o={}
    for t,k in(('Ds','setas'),('Dp','plantas')):
        e=E[k].get(f"{round(r['lat']*2)/2},{round(r['lon']*2)/2},{r['iso'][:4]}") or {}; d=[(per.di(q),v) for q,v in e.items() if q[5:]!='01-01']; d=[(j,v) for j,v in d if abs(j-i)>3 and 95<=j<per.N]
        if len(d)>=8: j,w=map(np.array,zip(*d)); o[t]=rng.choice(j,n,p=w/w.sum())
    dy=date.fromisoformat(r['iso']).timetuple().tm_yday; A=np.array([(date(a,1,1)-per.D0).days+dy-1+k for a in per.Y if a!=y for k in(-7,0,7)]); o['A']=A[(A>=95)&(A<per.N)]; return o
def notas(per,W,R,E,seed=5,cal=None,solo=None):
    """Por cita y pregunta: parte de los días de control con peor nota que el día de la cita, para cada modelo"""
    rng=np.random.default_rng(seed); cells=sorted({gc(r['lat'],r['lon']) for r in R}); ci={c:k for k,c in enumerate(cells)}; W=W or per.tiempo(cells); out=[]; NM={}
    sig={}
    for r in R:
        c=gc(r['lat'],r['lon']); k=ci[c]; i=per.di(r['iso'])
        if not 95<=i<per.N: continue
        h=ts._topo(REL,r['lat'],r['lon'])[0]; h=h if np.isfinite(h) else alt_celda(c); dz=-.0065*(h-alt_celda(c)); 
        if not np.isfinite(dz): continue
        q=controles(per,E,r,rng); I=np.concatenate([[i]]+[q[t] for t in q]); sp=r['g']; B=señales(per,W,k,dz,I,r['lat'])
        ok=np.isfinite(B[:,48]); B[~ok,48]=.3
        if not np.isfinite(B).all() or not ok[0]: continue
        d=per.doy[I]; T20=(W['T'][k]+dz)[I[:,None]-np.arange(20)].mean(1); r45=np.sqrt(B[:,:45].sum(1)); V={'lluvia45':r45,'calendario':cal[sp][d-1] if cal else np.zeros(len(d))}
        if sp in('niscalo','cardo'): V['app']=app_otras(B,T20,d,sp)
        else:
            V['app']=app_bol(B,d,sp); T_=(T20-10)/5; V['receta']=np.c_[curva(RG['Q'][sp],d),r45,T_,T_**2]@np.array(RG['c'])
            if k not in sig: s_=sh.compute_signals(W['P'][k:k+1],W['T'][k:k+1],W['TN'][k:k+1]); sig[k]=(s_,sh.normals(s_,per.doy))
            s_,n_=sig[k]; s2={a:(b[0]+dz if a.startswith(('temp','tmin','coldest')) else b[0]) for a,b in s_.items()}; n2={a:(b[0]+dz if a in('temp20_mean','tmin10_mean') else b[0]) for a,b in n_.items()}
            V['congelado']=sh.raw_score(MD,sh.build_features(s2,n2,MD['calendar'][sh.SPECIES.index(sp)],I,per.doy))
        a=1; o=dict(r); o['alt_m']=float(h); o['v']={'n':{t:len(q[t]) for t in q},'app':V['app'].round(5).tolist(),'gate':puerta(sp)[d].round(4).tolist(),'ok':ok.astype(int).tolist(),'P':np.round(piezas(B,sp),4).tolist(),'cong':V['congelado'].round(5).tolist() if 'congelado' in V else None}
        for t in q: e=a+len(q[t]); o[t]={m:float(np.mean((v[0]>v[a:e])+.5*(v[0]==v[a:e]))) for m,v in V.items()}; a=e
        o['doy']=int(d[0]); o['ctrl_doy']=per.doy[q['Ds']].tolist() if 'Ds' in q else None; out.append(o)
    return out
def calendarios():
    """Aprendido con citas modernas fuera del centro: densidad de citas frente a días con buscadores"""
    from train_shadow_model import smooth
    per=Per(False); R=[r for r in cargar(False) if not r['centro']]; E=esfuerzo(False); rng=np.random.default_rng(9); C={}
    for sp in SP:
        a=[];b=[]
        for r in R:
            if r['g']!=sp: continue
            q=controles(per,E,r,rng)
            if 'Ds' in q: a.append(date.fromisoformat(r['iso']).timetuple().tm_yday); b+=per.doy[q['Ds']].tolist()
        C[sp]=np.log((smooth(np.array(a),12)+.03/366)/(smooth(np.array(b),12)+.15/366)); print(sp,'calendario con',len(a),'mejor día',int(C[sp].argmax())+1)
    return C
def piezas(B,sp):
    """Las piezas de la fórmula por separado, en el mismo sitio neutro que app_bol"""
    p=PR[sp]; f=FC[sp]/100; r=B[:,:46]; e=np.where(r>.2,np.maximum(r-1.2*f**1.3,0),0); api=e[:,:26]@np.exp(-.03*np.arange(26)); lo,hi=p.get('rain_pulse_lag_days',(8,22)); pulse=e[:,lo:hi+1].sum(1); wind=8*(.45+.85*.4)*(1-.55*f)
    et=np.clip(.55*(1-.6*f)+.012*wind,.15,1.8); sm=B[:,48]+.0014*(api-35)-.028*(et-.7)*(B[:,49]/2.2); a,b=p.get('frost_soil_ramp',(2.5,6.))
    return np.c_[B[:,46],sm,api,np.clip((pulse-4)/20,0,1),np.clip((B[:,47]-a)/max(b-a,.5),0,1),r[:,:29].sum(1),r[:,:45].sum(1)]
def trozo(a): v,R,E,C,k=a; return notas(Per(v),None,R,E,seed=100+k,cal=C)
if __name__=='__main__':
    t=time.time(); import pickle
    if not os.path.exists(S+'vie/cal.pkl'): pickle.dump(calendarios(),open(S+'vie/cal.pkl','wb'))
    C=pickle.load(open(S+'vie/cal.pkl','rb')); v=sys.argv[1]=='viejas'; R=[r for r in cargar(v) if r['g'] in SP[:4]]; E=esfuerzo(v); from concurrent.futures import ProcessPoolExecutor
    cs=sorted({gc(r['lat'],r['lon']) for r in R}); K=16; ch=[[r for r in R if cs.index(gc(r['lat'],r['lon']))%K==k] for k in range(K)]
    with ProcessPoolExecutor(4) as ex: o=sum(ex.map(trozo,[(v,c,E,C,k) for k,c in enumerate(ch) if c]),[])
    json.dump(o,open(S+f'vie/pz_{sys.argv[1]}.json','w')); print(sys.argv[1],len(R),'->',len(o),round(time.time()-t))

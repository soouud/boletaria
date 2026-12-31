from a4_notas import *; import pickle; from concurrent.futures import ProcessPoolExecutor
C=pickle.load(open(S+'vie/cal.pkl','rb')); 
def ruido(R,c,seed):
    g=np.random.default_rng(seed); o=[]
    for r in R:
        r=dict(r); i=date.fromisoformat(r['iso'])
        if c[0]=='fecha': i=i+timedelta(days=int(g.integers(-c[1],c[1]+1)))
        if c[0]=='sitio': a=g.uniform(0,6.283); q=c[1]*np.sqrt(g.uniform()); r['lat']+=q*np.cos(a)/111.2; r['lon']+=q*np.sin(a)/84
        if c[0]=='azar' and g.uniform()<c[1]/100: j=R[g.integers(len(R))]; i=date.fromisoformat(j['iso']).replace(year=i.year) if j['iso'][5:]!='02-29' else i
        if i.year!=r['y']: i=date.fromisoformat(r['iso'])
        r['iso']=i.isoformat(); o.append(r)
    return o
def uno(a):
    c,sp,R,E,k=a; per=Per(False); q=[r for r in ruido(R,c,k) if 36<=r['lat']<=44.5 and -10<=r['lon']<=4.5]; o=notas(per,None,q,E,seed=k,cal=C); return c,sp,[(r['y'],{t:r[t] for t in('Ds','A') if t in r}) for r in o]
if __name__=='__main__':
    R=[r for r in cargar(False) if r['centro'] or not r['libre']]; E=esfuerzo(False); g=np.random.default_rng(4); CASOS=[('nada',0),('fecha',3),('fecha',7),('fecha',14),('sitio',10),('sitio',25),('azar',10),('azar',25),('azar',50)]; J=[]
    for sp,n in(('niscalo',500),('edulis',300),('cardo',300)):
        q=[r for r in R if r['g']==sp]; q=[q[i] for i in g.permutation(len(q))[:n]]
        for c in CASOS: J.append((c,sp,q,E,7))
    J=[j for j in J if j[1]==sys.argv[1]]; out={}
    with ProcessPoolExecutor(2) as ex:
        for c,sp,o in ex.map(uno,J):
            m='congelado' if sp=='edulis' else 'app'; out[f'{sp} {c[0]} {c[1]}']={t:round(float(np.mean([v[t][m] for _,v in o if t in v])),3) for t in('Ds','A')}; print(sp,c,out[f'{sp} {c[0]} {c[1]}'],flush=True)
    json.dump(out,open(f'n3_{sys.argv[1]}.json','w'))

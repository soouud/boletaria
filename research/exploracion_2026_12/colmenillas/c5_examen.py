from ev import *
Z=np.load('pred.npz'); V={'regla':Z['fecha_29'],'calendario':Z['solo_fecha'],'lluvia 29':LL[29],'calor 29':Z['calor_29'],'solo calor':Z['solo_calor']}; ok=~bad; c_=cen&ok; res={}
ZO={'centro':c_,'resto de España':es&~cen&ok}
for n,z_ in ZO.items():
    for t in('Dp','Ds','A'):
        R={k:auc(v,(tp==t)&z_[st]) for k,v in V.items()}; s=R['regla'][1]; r=res[f'{n} {t}']=dict(n=len(s),**{k:round(float(a[0].mean()),3) for k,a in R.items()},ic=bo(R['regla'][0],yr[s]).round(3).tolist(),menos_calendario=bo(R['regla'][0]-R['calendario'][0],yr[s]).round(3).tolist()); print(n,t,r)
def dentro(v,t,z_):
    o=[];s=[]
    for k in np.flatnonzero(y&(tp==t)&z_[st]):
        if not 60<=d[k]<=151: continue
        e=k+1
        while e<len(y) and not y[e]: e+=1
        j=np.arange(k+1,e); j=j[(d[j]>=60)&(d[j]<=151)]
        if len(j)>=2: q=v[j]; o.append(np.mean((v[k]>q)+.5*(v[k]==q))); s.append(st[k])
    return np.array(o),np.array(s)
for n,z_ in ZO.items():
    for t in('Dp','Ds'):
        R={k:dentro(v,t,z_) for k,v in V.items()}; s=R['regla'][1]; r=res[f'{n} {t} dentro de marzo-mayo']=dict(n=len(s),**{k:round(float(a[0].mean()),3) for k,a in R.items()},ic=bo(R['regla'][0],yr[s]).round(3).tolist(),menos_calendario=bo(R['regla'][0]-R['calendario'][0],yr[s]).round(3).tolist()); print(n,t,'DENTRO',r)
json.dump(res,open('res.json','w'),ensure_ascii=False,indent=1)
print('años centro',dict(zip(*map(lambda q:q.tolist(),np.unique(yr[c_],return_counts=True)))),'personas',len({m['ob'] for m,c in zip(M,c_) if c}))
sel=free&~cen&ok; q,W,c=ajuste(sel,'fecha',29); print('época',q.round(1),'pesos',c.round(4),'temp ideal',round(10-5*c[2]/(2*c[3]),1)); s=W@c; k=y&(tp=='A')&es[st]; tch=np.percentile(s[k&ok[st]],85); no=lambda m:np.percentile(np.minimum(1,np.exp(s[m]-tch))*100,[10,25,50,75,90]).round(); print('nota en citas del centro',no(k&c_[st]),'misma fecha otros años',no(~y&(tp=='A')&c_[st]))
np.savez('final.npz',q=q,c=c,t=tch)
alt=np.array([m['alt'] if m['alt'] is not None else np.nan for m in M]); do=np.array([date.fromisoformat(m['iso']).timetuple().tm_yday for m in M]); a=alt[c_]; b=do[c_]; g_=np.isfinite(a)&(b<200)&(b>50)
for lo_,hi in((0,700),(700,900),(900,1100),(1100,2000)): m=g_&(a>=lo_)&(a<hi); print('altitud',lo_,hi,'n',m.sum(),'día mediano',(date(2025,1,1)+timedelta(days=int(np.median(b[m]))-1)).strftime('%d-%b') if m.any() else '')
CF=json.load(open('confusiones.json')); ce=lambda x:x['c']=='ES' and 40<=x['lat']<=42.6 and -7<=x['lon']<=-1.6
for g,n in(('gyr','Gyromitra'),('ver','Verpa')): u=[x for x in CF if x['g']==g and ce(x)]; print(n,'centro',len(u),'mar-may',sum(x['iso'][5:7] in('03','04','05') for x in u),'esculenta',sum('esculenta' in str(x['sp']) for x in u))
rx=lambda m:(m.get('rem','')+' '+m.get('hab','')).lower(); E=[m for m in M if m['c']=='ES']; print('con nota o hábitat',sum(len(rx(m).strip())>2 for m in E),'de',len(E),'| quemado',sum(any(w in rx(m) for w in('quemad','incend','cremad','fuego','burn')) for m in E),'| ribera/fresno/olmo/chopo',sum(any(w in rx(m) for w in('riber','fresn','olmo','ulmus','chop','popul','fraxin')) for m in E),'| jardín/corteza',sum(any(w in rx(m) for w in('jard','parque','corteza','mulch')) for m in E))

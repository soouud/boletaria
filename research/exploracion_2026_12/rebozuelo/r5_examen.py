from ev import *
Z=np.load('pred.npz'); V={'regla':Z['R2_15'],'calendario':Z['cal_R2'],'época de todas (R1)':Z['cal_R1'],'R1 15':Z['R1_15'],'lluvia 15':LL[15],'reticulatus app':dyn(B,d,PR['reticulatus'],'reticulatus')}
ok=~bad; ZO={'centro':cen&ok,'España seca fuera':es&~cen&seco&ok,'España húmeda':es&~cen&~seco&ok,'Portugal, Italia y Francia secas':~es&seco&ok}
res={}
for n,z_ in ZO.items():
    for t in('Dp','Ds','A'):
        R={k:auc(v,(tp==t)&z_[st]) for k,v in V.items()}; s=R['regla'][1]; b=bo(R['regla'][0],yr[s]); q=bo(R['regla'][0]-R['calendario'][0],yr[s]); r=bo(R['regla'][0]-R['reticulatus app'][0],yr[s]); res[n+' '+t]=dict(n=len(s),**{k:round(float(a[0].mean()),3) for k,a in R.items()},ic=[round(float(x),3) for x in b],dif_cal=[round(float(x),3) for x in q],dif_ret=[round(float(x),3) for x in r])
        print(n,t,res[n+' '+t])
print('años en centro',np.unique(yr[cen&ok],return_counts=True)); 
# sensibilidad: solo mayo-julio; y cuántas personas distintas hay detrás
md=np.array([m['iso'][5:7] for m in M]); pv=cen&ok&np.isin(md,['05','06','07']); print('personas centro',len({m['ob'] for m,c in zip(M,cen) if c}))
for t in('Ds','A'): a,s=auc(V['regla'],(tp==t)&pv[st]); c,_=auc(V['calendario'],(tp==t)&pv[st]); print('mayo-julio',t,len(a),a.mean().round(3),bo(a,yr[s]).round(3),'cal',c.mean().round(3))
# ajuste final y forma
Q,W,c=ajuste(free&~cen&ok&seco,free&~cen&ok&seco,15); s=W@c; cu=np.exp(curva(Q)); print('curva',Q.round(1),'pesos',c.round(3),'temp ideal',round(10+5*(-c[2]/(2*c[3])),1) if c[3]<0 else 'sin tope'); print('época por mes (día 15)',{m:round(float(cu[int((m-1)*30.4+14)]),2) for m in range(1,13)})
json.dump(res,open('res.json','w'),ensure_ascii=False,indent=1)
o=json.load(open('omphalotus.json')); ce=lambda x:x['c']=='ES' and 40<=x['lat']<=42.6 and -7<=x['lon']<=-1.6; a=[x['iso'][5:7] for x in o if ce(x)]; print('seta del olivo, centro',len(a),'mayo-julio',sum(x in('05','06','07') for x in a),'sep-dic',sum(x in('09','10','11','12') for x in a))
a=[m['iso'][5:7] for m,k in zip(M,cen) if k]; print('rebozuelo centro',len(a),'mayo-julio',sum(x in('05','06','07') for x in a),'sep-dic',sum(x in('09','10','11','12') for x in a))

from ev import *
Z=np.load('pred.npz'); ok=~bad; c_=cen&ok; md=np.array([int(m['iso'][5:7]) for m in M])
print('libres en el centro',(free&c_).sum(),'| especie',{k:sum(1 for m,q in zip(M,c_) if q and m['sp']==k) for k in {m['sp'] for m in M}})
ret=dyn(B,d,PR['reticulatus'],'reticulatus'); retsin=dyn(B,d,PR['reticulatus'],'reticulatus',gate=False)
def linea(n,v,z_=c_):
    o=[]
    for t in('Dp','Ds','A'): a,s=auc(v,(tp==t)&z_[st]); b=bo(a,yr[s]); o.append(f'{t} {a.mean():.3f} ({b[0]:.2f}-{b[1]:.2f}) n={len(a)}')
    print(f'{n:34s}',' | '.join(o))
linea('reticulatus app',ret); linea('reticulatus sin temporada',retsin); linea('solo su temporada',dyn(B,d,PR['reticulatus'],'reticulatus',partes=True)[1]['epoca'])
x=d; w=lambda a,b,h=14: np.clip(np.minimum((x-(a-h))/h,((b+h)-x)/h),0,1); guia=np.maximum(np.maximum(w(105,196),.3*w(244,350)),.02)
linea('época de guía',np.log(guia)); tm=lambda k: .3*LL[15]+0*T
V=np.c_[np.log(guia),LL[15],T,T**2]; q,W,c=ajuste(free&~cen&ok&seco,free&~cen&ok&seco,15); linea('época de guía x tiempo de la regla',V@np.r_[.617,c[1:]])
alt=np.array([m['alt'] if m['alt'] is not None else np.nan for m in M]); la=np.array([m['lat'] for m in M]); lo=np.array([m['lon'] for m in M])
rg={'centro':c_,'Navarra, P. Vasco, Cantabria, Asturias, Galicia':es&~cen&~seco&(lo<-.7),'Pirineo y Cataluña húmeda':es&~cen&~seco&(lo>=-.7),'Cataluña y Levante secos':es&~cen&seco&(lo>-1.6),'Extremadura y Andalucía':es&~cen&seco&(la<40),'Portugal':np.array([m['c']=='PT' for m in M]),'Italia seca':np.array([m['c']=='IT' for m in M])&seco,'Francia seca':np.array([m['c']=='FR' for m in M])&seco}
for n,k in rg.items():
    k=k&ok; u=md[k]; print(f'{n:46s} n={k.sum():4d} ene-abr {np.mean(u<5):.0%} may-jun {np.isin(u,(5,6)).mean():.0%} jul-ago {np.isin(u,(7,8)).mean():.0%} sep-nov {np.isin(u,(9,10,11)).mean():.0%} dic {np.mean(u==12):.0%} | altitud mediana {np.nanmedian(alt[k]):.0f} m')
print('centro, altitud primavera',np.nanpercentile(alt[c_&np.isin(md,(5,6,7))],[10,50,90]).round(),'otoño',np.nanpercentile(alt[c_&(md>8)],[10,50,90]).round())
# cuánto cambia de un año a otro: la nota de junio en Rascafría-Lozoya
pr=[(m['iso'],round(m['lat'],3),round(m['lon'],3),m['unc'],m['alt'],m['sp'],'libre' if f else 'NC') for m,f,k in zip(M,free,c_) if k and (m['unc'] or 1e9)<=250]; print(len(pr)); json.dump(pr,open('precisas.json','w'))
from boletus_madrid.config import load_zones_config
Zc=load_zones_config(); Zc=Zc.get('zones',Zc); 
bb={k:v['bbox_wgs84'] for k,v in Zc.items() if isinstance(v,dict) and 'bbox_wgs84' in v}
print({k:sum(b['min_lat']<=la[i]<=b['max_lat'] and b['min_lon']<=lo[i]<=b['max_lon'] for i in np.flatnonzero(c_)) for k,b in bb.items()})

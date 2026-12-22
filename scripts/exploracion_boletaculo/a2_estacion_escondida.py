# Se esconde cada estación y se intenta adivinar su tiempo: con ERA5 y con las estaciones vecinas
import rutas
from am import *; import time; t0=time.time()
M=monta(); ns=len(M['lat']); print('estaciones',ns,'cobertura lluvia por año',[int((np.isfinite(M['prec'][:,yr==y]).mean(1)>.8).sum()) for y in range(2010,2027)],round(time.time()-t0),flush=True)
cc=[gc(a,b) for a,b in zip(M['lat'],M['lon'])]; cells=sorted(set(cc)); ci={c:i for i,c in enumerate(cells)}; W=carga(cells); row=np.array([ci[c] for c in cc]); D=dem()
elc=np.array([np.nanmean([topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) for c in cells]); clim=np.nanmean(W['P'],1)[row]*365.25
CEN=(M['lat']>=40)&(M['lat']<=42.6)&(M['lon']>=-7)&(M['lon']<=-1.6); ok=(np.isfinite(M['prec'][:,:]).mean(1)>.35)&(np.isfinite(M['tmed']).mean(1)>.35)&np.isfinite(elc[row])
def r30(x): return roll(x[None],30)[0]
def met(o,e):
    m=np.isfinite(o)&np.isfinite(e); return m
R=[]
for i in np.where(ok)[0]:
    e=dict(prec=W['P'][row[i]],tmed=W['T'][row[i]]-.0065*(M['alt'][i]-elc[row[i]]),tmin=W['TN'][row[i]]-.0065*(M['alt'][i]-elc[row[i]]))
    a=rellena(M,M['lat'][i],M['lon'][i],M['alt'][i],quita=i); b=rellena(M,M['lat'][i],M['lon'][i],M['alt'][i],quita=i,clim=clim,cl0=clim[i]); r=dict(i=int(i),alt=float(M['alt'][i]),cen=bool(CEN[i]),km=a['km'])
    ob={k:M[k][i] for k in('prec','tmed','tmin')}
    for nm,x in(('era',e),('vec',a),('vecclima',b),('mezcla',{k:(e[k]+a[k])/2 for k in e})):
        for k in('prec','tmed','tmin'):
            m=np.isfinite(ob[k])&np.isfinite(e[k])&np.isfinite(a[k]); r[f'{nm} {k} dia']=float(np.abs(ob[k]-x[k])[m].mean())
        m0=np.isfinite(ob['prec'])&np.isfinite(e['prec'])&np.isfinite(a['prec']); g=lambda v:np.where(m0,v,0); full=roll(m0[None].astype(np.float32),30)[0]>=28; oto=full&np.isin(np.array([d.month for d in dates]),(9,10,11)); so,sx=r30(g(ob['prec'])),r30(g(x['prec']))
        r[f'{nm} prec 30d']=float(np.abs(so-sx)[oto].mean()); r[f'{nm} r30']=float(np.corrcoef(so[oto],sx[oto])[0,1]); r['media30']=float(so[oto].mean()); r[f'{nm} sesgo']=float(sx[oto].sum()/so[oto].sum()-1)
        dd=doy; an=lambda v:v-np.array([np.nanmean(v[oto&(np.abs(dd-q)<=10)]) if (oto&(np.abs(dd-q)<=10)).any() else np.nan for q in range(367)])[dd]
        r[f'{nm} r30 rareza']=float(np.corrcoef(an(so)[oto],an(sx)[oto])[0,1])
        if nm!='mezcla' or True: h=np.isfinite(ob['tmin'])&np.isfinite(e['tmin'])&np.isfinite(a['tmin']); fo,fx=ob['tmin'][h]<=0,x['tmin'][h]<=0; r[f'{nm} helada F1']=float(2*(fo&fx).sum()/max(1,fo.sum()+fx.sum())) if fo.sum()>50 else np.nan
    R.append(r)
json.dump(R,open('loso.json','w'))
for t,s in(('España',lambda r:True),('centro',lambda r:r['cen']),('centro, más de 900 m',lambda r:r['cen'] and r['alt']>=900)):
    q=[r for r in R if s(r)]; print(f"\n{t}: {len(q)} estaciones; vecina más cercana a {np.nanmedian([r['km'] for r in q]):.0f} km; lluvia media 30 d otoño {np.mean([r['media30'] for r in q]):.0f} mm")
    for k in('prec dia','prec 30d','r30','r30 rareza','sesgo','tmed dia','tmin dia','helada F1'): print(f'  {k:12s}',{nm:round(float(np.nanmean([r[f"{nm} {k}"] for r in q])),3) for nm in('era','vec','vecclima','mezcla')},'vecinas mejor en',f"{np.nanmean([(r[f'vec {k}']<r[f'era {k}']) if k[:2]!='r3' and k!='helada F1' and k!='sesgo' else (r[f'vec {k}']>r[f'era {k}']) if k!='sesgo' else abs(r['vec sesgo'])<abs(r['era sesgo']) for r in q])*100:.0f}%")
print(round(time.time()-t0),'s')

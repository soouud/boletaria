import rutas
from am import *; M=monta(); L=[r['i'] for r in json.load(open('loso.json')) if r['cen'] and r['alt']>=900]; mo=np.array([d.month for d in dates]); o={}
for k in(1,2,3,5,8):
    q=[]
    for i in L:
        a=rellena(M,M['lat'][i],M['lon'][i],M['alt'][i],quita=i,k=k); m=np.isfinite(M['prec'][i])&np.isfinite(a['prec']); g=lambda v:roll(np.where(m,v,0)[None],30)[0]; f=(roll(m[None].astype(np.float32),30)[0]>=28)&np.isin(mo,(9,10,11)); q.append([np.abs(g(M['prec'][i])-g(a['prec']))[f].mean(),np.nanmean(np.abs(M['tmed'][i]-a['tmed'])),np.nanmean(np.abs(M['tmin'][i]-a['tmin']))])
    print(k,'estaciones -> error lluvia 30 d, media, mínima:',np.nanmean(q,0).round(2))
# estaciones útiles dentro o cerca de las comarcas de la app
import yaml; Z=yaml.safe_load(open(rutas.RAIZ/'config'/'madrid_zones.yaml')); Z=Z.get('zones',Z); rec=np.isfinite(M['prec'][:,di('2025-12-01'):di('2026-12-01')]).mean(1)>.8
for z,c in (Z.items() if isinstance(Z,dict) else [(x['id'],x) for x in Z]):
    b=c.get('bbox_wgs84') or c.get('bbox'); 
    if not b: print(z,list(c)[:8]); continue
    b=[b[k] for k in('min_lon','min_lat','max_lon','max_lat')] if isinstance(b,dict) else b; la,lo=(b[1]+b[3])/2,(b[0]+b[2])/2; d=dist(la,lo,M['lat'],M['lon']); j=[i for i in np.argsort(d) if rec[i] and d[i]<=35][:6]; print(z,[(str(M['id'][i]),str(M['nom'][i])[:22],int(M['alt'][i]),int(d[i])) for i in j])

import rutas
from am import *; import yaml; M=monta(); Z=yaml.safe_load(open(rutas.RAIZ/'config'/'madrid_zones.yaml'))['zones']; mo=np.array([d.month for d in dates])
rec=np.isfinite(M['prec'][:,di('2025-12-01'):di('2026-12-01')]).mean(1); lar=np.isfinite(M['prec'][:,di('2016-01-01'):di('2026-12-01')]).mean(1); id2={s:i for i,s in enumerate(M['id'])}
def mezcla(cand,la,lo,z,p=2,gr=0.,k=5,pv=30,gt=(.0060,.0040)):
    cand=np.array(cand); d=dist(la,lo,M['lat'][cand],M['lon'][cand]); e=np.hypot(d,np.abs(M['alt'][cand]-z)/1000*pv); o=np.argsort(e); cand=cand[o]; w=1/np.maximum(e[o],3)**p; out={}
    for v in('prec','tmed','tmin'):
        a=M[v][cand].astype(float); dz=z-M['alt'][cand]
        a=a*np.clip(1+gr*dz,.7,1.4)[:,None] if v=='prec' else a-gt[v=='tmin']*dz[:,None]
        ok=np.isfinite(a); ok&=np.cumsum(ok,0)<=k; W=ok*w[:,None]; s=W.sum(0); out[v]=np.where(s>0,(np.where(ok,a,0)*W).sum(0)/np.where(s>0,s,1),np.nan)
    return out
def punto(x,ze,z,gr=.00035): return dict(prec=x['prec']*np.clip(1+gr*(z-ze),.85,1.30),tmed=x['tmed']-.0065*(z-ze),tmin=x['tmin']-.0065*(z-ze))  # lo que hace después la app
def err(x,i,ref):
    o=M['prec'][i]; m=np.isfinite(o)&np.isfinite(x['prec'])&np.isfinite(ref['prec']); g=lambda v:roll(np.where(m,v,0)[None],30)[0]; f=(roll(m[None].astype(np.float32),30)[0]>=27)&np.isin(mo,(9,10,11))
    t=[np.nanmean(np.abs(M[v][i]-x[v])[np.isfinite(ref[v])]) for v in('tmed','tmin')]; return [np.abs(g(o)-g(x['prec']))[f].mean(),*t]
if __name__=='__main__':
    V={'mezcla p2':{},'mezcla p1':dict(p=1),'mezcla p2 lluvia+altitud':dict(gr=.00035),'mezcla p1 lluvia+altitud':dict(gr=.00035,p=1),'k3':dict(k=3),'k8':dict(k=8),'vertical 60':dict(pv=60)}; T={k:[] for k in['una estación','ERA5',*V]}
    cells=[gc((c['bbox_wgs84']['min_lat']+c['bbox_wgs84']['max_lat'])/2,(c['bbox_wgs84']['min_lon']+c['bbox_wgs84']['max_lon'])/2) for c in Z.values()]; W=carga(cells); D=dem(); det={}
    for n,(z,c) in enumerate(Z.items()):
        b=c['bbox_wgs84']; la,lo=(b['min_lat']+b['max_lat'])/2,(b['min_lon']+b['max_lon'])/2; r=c['ref_station']; ri=id2[r['idema']]; ze=r['elev_m']; d=dist(la,lo,M['lat'],M['lon']); cand=[i for i in range(len(d)) if d[i]<=45 and lar[i]>.5]
        el=np.nanmean([topo(D,36+cells[n][0]*.25+a,-10+cells[n][1]*.25+q)[0] for a in(-.1,0,.1) for q in(-.1,0,.1)])
        for i in cand:
            if i==ri or d[i]>25 or M['alt'][i]<800: continue
            una={v:M[v][ri].astype(float)-(0 if v=='prec' else .0) for v in('prec','tmed','tmin')}; ref=punto(una,ze,M['alt'][i]); L={'una estación':ref,'ERA5':punto(dict(prec=W['P'][n],tmed=W['T'][n]-.0065*(ze-el),tmin=W['TN'][n]-.0065*(ze-el)),ze,M['alt'][i])}
            for k,a in V.items(): L[k]=punto(mezcla([j for j in cand if j!=i],la,lo,ze,**a),ze,M['alt'][i])
            for k in L: T[k].append(err(L[k],i,ref))
            det.setdefault(z,[]).append((str(M['id'][i]),str(M['nom'][i])[:18],int(d[i]),[round(float(x),1) for x in T['una estación'][-1]],[round(float(x),1) for x in T['mezcla p2'][-1]]))
    print(len(T['ERA5']),'parejas comarca-estación escondida'); 
    for k,v in T.items(): v=np.array(v); u=np.array(T['una estación']); print(f'{k:28s} lluvia30 {v[:,0].mean():.1f} media {v[:,1].mean():.2f} mínima {v[:,2].mean():.2f} | mejor que una estación en {(v<u).mean(0).round(2)}')
    for z,l in det.items(): print(z); [print('   ',x) for x in l]

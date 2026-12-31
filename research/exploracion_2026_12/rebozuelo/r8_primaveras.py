# fórmula de reticulatus de la app en junio, primaveras 2016-2025, en las comarcas (clima archivado)
from ev import *; import gzip
import yaml; Zc=yaml.safe_load(open(RP+'config/madrid_zones.yaml')); print(list(Zc)[:6]); 
zs=Zc.get('zones',Zc); it=zs.items() if isinstance(zs,dict) else [(z.get('id') or z.get('zone_id'),z) for z in zs]
la=np.array([m['lat'] for m in M]); lo=np.array([m['lon'] for m in M]); tot=np.zeros(len(M),bool)
for k,v in it:
    b=v.get('bbox_wgs84') if isinstance(v,dict) else None
    if not b: continue
    i=(la>=b['min_lat'])&(la<=b['max_lat'])&(lo>=b['min_lon'])&(lo<=b['max_lon']); tot|=i; print(k,int(i.sum()))
print('dentro de las comarcas',int(tot.sum()),'de',int(cen.sum()))
# señal de tiempo de reticulatus del 1-may al 15-jul por año, celda de Lozoya
i,j=gc(40.88,-3.82); W=dict(p=np.full(N,np.nan),t=np.full((3,N),np.nan),sm1=np.full(N,np.nan),st2=np.full(N,np.nan)); E0=(D0-date(1970,1,1)).days
for q in W:
    for f in glob.glob(f'era/{q}_*.npy'):
        o=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[:,i,j]
        for k in range(a.shape[1]):
            if 0<=o+k<N and np.isfinite(a[0,k]): 
                if q=='t': W[q][:,o+k]=a[:,k]
                else: W[q][o+k]=a[0,k]
P=np.nan_to_num(W['p']); ref=dyn(B[(tp=='A')&y&cen[st]],d[(tp=='A')&y&cen[st]],PR['reticulatus'],'reticulatus'); print('nota app reticulatus en días de cita de rebozuelo',np.percentile(ref*100,[10,25,50,75,90]).round())
for a in range(2015,2027):
    I_=[(date(a,5,1)-D0).days+k for k in range(76)]; R_=np.array([np.r_[P[n-45:n+1][::-1],W['st2'][n-4:n+1].mean(),W['st2'][n-4:n+1].min(),W['sm1'][n],4.] for n in I_]); f=dyn(np.nan_to_num(R_),DOY[I_],PR['reticulatus'],'reticulatus'); nc=sum(1 for m in M if m['centro'] and m['y']==a and m['iso'][5:7] in('05','06','07')); print(a,'lluvia mayo-junio',round(P[I_[0]:I_[0]+61].sum()),'días con nota >=50:',int((f>=.5).sum()),'media',round(f.mean()*100),'| citas de rebozuelo',nc)

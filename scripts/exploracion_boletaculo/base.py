# Junta tiempo, verdor, relieve y citas, y calcula ~60 variables por cita y día
import json,glob,math,sys,warnings; warnings.filterwarnings('ignore'); import rutas
import numpy as np; from datetime import date,timedelta
import run_honest_validation as hv
D0=date(2009,1,1); N=(date(2027,1,1)-D0).days; E0=(D0-date(1970,1,1)).days
dates=[D0+timedelta(days=i) for i in range(N)]; doy=np.array([d.timetuple().tm_yday for d in dates]); yr=np.array([d.year for d in dates])
di=lambda iso:(date.fromisoformat(iso)-D0).days
SP=['Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus']
gc=lambda la,lo:(int(round((la-36)/.25)),int(round((lo+10)/.25)))
def dem():
    import rasterio
    out={}
    for f in glob.glob('dem/*.tif'):
        la,lo=map(int,f[4:-4].split('_'))
        with rasterio.open(f) as r: out[la,lo]=r.read(1).astype(np.float32)
    return out
def topo(D,la,lo):
    t=(math.floor(la),math.floor(lo)); a=D.get(t)
    if a is None: return [np.nan]*6
    h,w=a.shape; i=min(h-1,int((t[0]+1-la)*h)); j=min(w-1,int((lo-t[1])*w)); g=lambda k:a[max(0,i-k):i+k+1,max(0,j-k):j+k+1]
    s=g(2); dy=111200/h; dx=111200*math.cos(math.radians(la))/w; gy,gx=np.gradient(s,dy,dx); sy,sx=float(gy.mean()),float(gx.mean()); sl=math.degrees(math.atan(math.hypot(sx,sy))); asp=math.atan2(-sx,sy)  # hacia dónde cae
    return [float(np.median(g(1))),sl,math.cos(asp)*min(sl,30)/30,math.sin(asp)*min(sl,30)/30,float(g(1).mean()-g(6).mean()),float(g(6).std())]
def carga(cells):
    ix=np.array(cells); out={}
    for k,ch in {'p':1,'t':3,'td':1,'sm1':1,'sm2':1,'sm3':1,'st2':1,'rad':1,'sn':1}.items():
        A=np.full((ch,len(cells),N),np.nan,np.float32)
        for f in glob.glob(f'era/{k}_*.npy'):
            d=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[:,ix[:,0],ix[:,1]]; n=a.shape[2]; s=max(0,-d); e=min(n,N-d)
            if e>s: b=a[:,:,s:e]; dst=A[:,:,d+s:d+e]; ok=np.isfinite(b); dst[ok]=b[ok]
        out[k]=A
    return dict(P=out['p'][0],T=out['t'][0],TN=out['t'][1],TX=out['t'][2],TD=out['td'][0],S1=out['sm1'][0],S2=out['sm2'][0],S3=out['sm3'][0],ST=out['st2'][0],R=out['rad'][0],SN=out['sn'][0])
def roll(a,n):
    c=np.cumsum(np.concatenate([np.zeros((a.shape[0],1)),np.nan_to_num(a).astype(np.float64)],1),1); o=np.full(a.shape,np.nan,np.float32); o[:,n-1:]=c[:,n:]-c[:,:-n]; return o
def lag(a,k): o=np.full(a.shape,np.nan,np.float32); o[:,k:]=a[:,:-k]; return o
def rmin(a,n):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    o=np.full(a.shape,np.nan,np.float32); o[:,n-1:]=np.nanmin(sw(a,n,1),2); return o
def normal(a,h=10):  # media y desviación por día del año en cada celda, con todos los años
    m=np.empty((a.shape[0],367),np.float32); s=m.copy(); b=np.stack([a[:,doy==d][:,:18] if (doy==d).sum()>=18 else np.pad(a[:,doy==d],((0,0),(0,18-(doy==d).sum())),constant_values=np.nan) for d in range(1,367)],1)
    for d in range(366):
        w=b[:,[(d+o)%366 for o in range(-h,h+1)]].reshape(a.shape[0],-1); m[:,d+1]=np.nanmean(w,1); s[:,d+1]=np.nanstd(w,1)
    m[:,0]=m[:,1]; s[:,0]=s[:,1]; return m,s
def señales(W,lat):
    P,T,TN,TX=W['P'],W['T'],W['TN'],W['TX']; et=np.stack([hv._hargreaves(T[i],TN[i],TX[i],lat[i],doy) for i in range(len(lat))]).astype(np.float32)
    es=lambda t:.6108*np.exp(17.27*t/(t+237.3)); vpd=np.maximum(0,es((T+TX)/2)-es(W['TD'])); r=lambda n:roll(P,n)
    F={}
    for n in(3,7,15,30,45,60,90): F[f'lluvia{n}']=np.sqrt(np.maximum(r(n),0))
    F['lluvia 8-22']=np.sqrt(np.maximum(lag(r(15),7),0)); F['lluvia 15-45']=np.sqrt(np.maximum(lag(r(31),14),0)); F['lluvia 180']=np.sqrt(np.maximum(r(180),0)); F['lluvia 365']=np.sqrt(np.maximum(r(365),0))
    for n in(30,60,90): F[f'balance{n}']=roll(P-et,n)/50
    m=np.zeros_like(P); m3=roll(P,3); 
    for umb,nm in((15,'dias desde 15mm'),(30,'dias desde 30mm')):
        c=np.full(P.shape[0],60.); o=np.empty_like(P)
        for i in range(N): c=np.where(np.nan_to_num(m3[:,i])>=umb,0,np.minimum(c+1,60)); o[:,i]=c
        F[nm]=np.log1p(o)
    F['dias con lluvia 30']=roll((P>=1).astype(np.float32),30)
    for k in('S1','S2','S3'): F['hum '+k]=roll(W[k],7)/7; 
    F['hum S1 30']=roll(W['S1'],30)/30; F['hum S2 sube 20']=roll(W['S2'],5)/5-lag(roll(W['S2'],5)/5,20)
    for n in(7,20,45): F[f'temp{n}']=roll(T,n)/n
    F['max 20']=roll(TX,20)/20; F['min 10']=roll(TN,10)/10; F['min abs 14']=rmin(TN,14); F['min abs 30']=rmin(TN,30); F['amplitud 10']=roll(TX-TN,10)/10
    F['suelo 10']=roll(W['ST'],10)/10; F['bajada temp']=roll(T,10)/10-lag(roll(T,20)/20,10); F['suelo baja 20']=F['suelo 10']-lag(F['suelo 10'],20)
    F['sequedad aire 7']=roll(vpd,7)/7; F['sequedad aire 30']=roll(vpd,30)/30; F['sol 15']=roll(W['R'],15)/1500; F['nieve 120']=np.log1p(np.nan_to_num(roll(W['SN'],120)))
    for nm,a,b in(('verano max',TX,(7,8)),):
        o=np.full(P.shape,np.nan,np.float32)
        for y in range(2009,2027):
            i0,i1=di(f'{y}-07-01'),di(f'{y}-08-31')+1; o[:,i1:min(N,i1+300)]=np.nanmean(a[:,i0:i1],1)[:,None]
        F[nm]=o
    F['_temp20']=F['temp20']; return F
RAR=['lluvia15','lluvia30','lluvia45','lluvia90','lluvia 180','lluvia 365','balance60','hum S1','hum S2','hum S3','temp20','max 20','suelo 10','sequedad aire 30','verano max','sol 15']
def verdor(pts):
    z=np.load('ndvi.npz'); d=np.array([(date(int(x[:4]),int(x[4:6]),int(x[6:]))-D0).days for x in z['d']]); v=z['v']; la=(46.975-pts[:,0])/.05; lo=(pts[:,1]+9.975)/.05; i=np.clip(np.round(la).astype(int),0,219); j=np.clip(np.round(lo).astype(int),0,559)
    a=np.stack([z['a'][:,i,j]]).astype(np.float32)[0].T; a[(a<500)|(a>10000)]=np.nan; a/=1e4  # puntos x fechas
    dd=doy[d]; an=np.full_like(a,np.nan)
    for era in(False,True):  # cada satélite con su propia media: no se mezclan sensores
        for k in range(len(d)):
            if v[k]!=era: continue
            w=(v==era)&(np.minimum(abs(dd-dd[k]),366-abs(dd-dd[k]))<=15); an[:,k]=a[:,k]-np.nanmedian(a[:,w],1)
    def med(p,i0,i1): 
        w=(d>=i0)&(d<=i1); x=an[p,w]; return float(np.nanmedian(x)) if np.isfinite(x).sum()>=2 else np.nan
    return med

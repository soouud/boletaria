# Matrices estación x día y relleno en cualquier punto con las estaciones vecinas
import rutas
from base import *; import gzip,os
A='aemet/'
def num(v):
    if v is None: return np.nan
    v=v.strip()
    if v=='Ip': return .05
    if v in('Acum',''): return np.nan
    try: return float(v.replace(',','.'))
    except ValueError: return np.nan
def gms(s): 
    d=int(s[:-5])+int(s[-5:-3])/60+int(s[-3:-1])/3600; return -d if s[-1] in 'SW' else d
def monta():
    if os.path.exists(A+'mat.npz'): z=np.load(A+'mat.npz'); return {k:z[k] for k in z.files}
    inv=[s for s in json.load(open(A+'inventario.json')) if gms(s['latitud'])>35.5]; ix={s['indicativo']:i for i,s in enumerate(inv)}
    M={k:np.full((len(inv),N),np.nan,np.float32) for k in('prec','tmed','tmin','tmax')}
    for f in sorted(glob.glob(A+'dias/*.json.gz')):
        for r in json.load(gzip.open(f,'rt')):
            i=ix.get(r['indicativo']); 
            if i is None: continue
            j=di(r['fecha'])
            for k in M: M[k][i,j]=num(r[k])
    M.update(lat=np.array([gms(s['latitud']) for s in inv]),lon=np.array([gms(s['longitud']) for s in inv]),alt=np.array([float(s['altitud']) for s in inv]),id=np.array([s['indicativo'] for s in inv]),nom=np.array([s['nombre'] for s in inv]))
    np.savez_compressed(A+'mat.npz',**M); return M
def dist(la,lo,La,Lo): return np.hypot((La-la)*111.2,(Lo-lo)*111.2*np.cos(np.radians(la)))
def vecinas(M,la,lo,z,k=6,rmax=70,quita=None,alt=600):
    d=dist(la,lo,M['lat'],M['lon'])+0.0; e=np.hypot(d,np.abs(M['alt']-z)/1000*30)  # 1.000 m de desnivel cuentan como 30 km
    if quita is not None: e[quita]=1e9
    o=np.argsort(e)[:25]; return o[(d[o]<=rmax)],e
def rellena(M,la,lo,z,quita=None,clim=None,cl0=None,k=5):
    """serie diaria en un punto: media de las k estaciones con dato ese día, por cercanía; temperatura ajustada por altitud"""
    o,e=vecinas(M,la,lo,z,quita=quita); out={}
    if len(o)==0: return {v:np.full(N,np.nan,np.float32) for v in('prec','tmed','tmin','tmax')}|{'n':0,'km':np.nan}
    w=1/np.maximum(e[o],2)**2
    for v in('prec','tmed','tmin','tmax'):
        a=M[v][o].astype(np.float64)
        if v=='prec':
            if clim is not None: a=a*np.clip(cl0/clim[o],.5,2)[:,None]
        else: a=a+{'tmed':.0060,'tmin':.0040,'tmax':.0070}[v]*(M['alt'][o]-z)[:,None]
        ok=np.isfinite(a); r=np.cumsum(ok,0); ok&=r<=k; W=ok*w[:,None]; s=W.sum(0); out[v]=np.where(s>0,np.nansum(np.where(ok,a,0)*W,0)/np.where(s>0,s,1),np.nan).astype(np.float32)
    out['n']=len(o); out['km']=float(dist(la,lo,M['lat'][o[0]],M['lon'][o[0]])); return out

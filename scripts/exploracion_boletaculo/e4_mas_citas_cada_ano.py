# Cada cita pesa al revés que la gente que buscaba setas ese año en esa zona: quita el efecto de «cada vez hay más citas»
import rutas
from exp import *; import pickle,sys
E=json.load(open('esf.json'))['setas']; R=pickle.load(open(sys.argv[1],'rb'))
ef=np.array([sum(E.get(f"{round(m['lat']*2)/2},{round(m['lon']*2)/2},{m['y']}",{}).values()) for m in M],float)
def b(v,w,yy,n=3000):
    u=np.unique(yy); r=np.random.default_rng(1); S=np.array([(v*w)[yy==k].sum() for k in u]); C=np.array([w[yy==k].sum() for k in u]); ix=r.integers(0,len(u),(n,len(u))); return S.sum()/C.sum(),*np.percentile(S[ix].sum(1)/C[ix].sum(1),[2.5,97.5])
for k in R:
    if k[2]!='A' or k[1]!=1: continue
    o=R[k]; ids=np.array(sorted(o)); v=np.array([o[i] for i in ids]); w=1/np.maximum(ef[ids],30); print(f'{k[0]:30s}{k[3]:34s}',*['%s %.3f [%.3f-%.3f]'%(n,*b(v[m],w[m],yr[ids][m])) for n,m in(('resto',~cen[ids]),('centro',cen[ids]))])

from com import *; import app; from app import dyn,PR
from boletus_madrid.model import shadow as sh; from train_shadow_model import smooth; from sklearn.linear_model import LogisticRegression; from scipy.optimize import minimize
import glob
app.FCC['reticulatus']=60.
z=np.load('tabla.npz'); X=z['X'].astype(float); B=z['B'].astype(float); st=z['st']; tp=z['tp']; y=z['y']==1; I=z['i']; d=DOY[I]; M=json.load(open('meta.json'))
bad=np.zeros(len(M),bool); bad[np.unique(st[~np.isfinite(np.c_[X,B]).all(1)])]=True; X=np.nan_to_num(X); B=np.nan_to_num(B)
yr=np.array([m['y'] for m in M]); cen=np.array([m['centro'] for m in M]); es=np.array([m['c']=='ES' for m in M]); free=np.array(['/by/' in m['lic'] or 'zero' in m['lic'] for m in M])
# lluvia normal de junio a agosto en cada punto (ERA5 2010-2025)
if not os.path.exists('verano.npy'):
    A={}; E0=(D0-date(1970,1,1)).days; ix=np.array([gc(m['lat'],m['lon']) for m in M]); s=np.zeros(len(M)); n=np.zeros(len(M))
    for f in sorted(glob.glob('era/p_*.npy')):
        o=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[0,ix[:,0],ix[:,1]]
        for k in range(a.shape[1]):
            j=o+k
            if 0<=j<N:
                D=D0+timedelta(days=j)
                if 2010<=D.year<=2025 and D.month in(6,7,8): v=a[:,k]; q=np.isfinite(v); s[q]+=v[q]; n[q]+=1
    np.save('verano.npy',s/np.maximum(n,1)*92)
ver=np.load('verano.npy'); seco=ver<150
FO=[(2010,2011,2012),(2013,2014),(2015,2016),(2017,2018),(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
T=(X[:,sh.FEATURES.index('temp20')]-10)/5; LL={n:np.sqrt(np.maximum(B[:,:n].sum(1),0)) for n in(15,29,45)}
def curva(q,x=None):
    x=np.arange(1,367) if x is None else x
    def b(m,a,c): z=(x-m+183)%366-183; return np.exp(-z**2/(2*np.where(z<0,abs(a)+5,abs(c)+5)**2))
    f=b(*q[:3])+np.exp(min(q[6],1.))*b(*q[3:6]); return np.log(f/f.max()+.01)
P0=np.array([160.,25.,25.,300.,25.,25.,np.log(.5)]); SG=np.array([20,8,8,20,8,8,.7])
def fitc(sel):
    a=np.flatnonzero(y&sel[st]&(tp=='Ds')); Dm=np.array([d[k:k+31] for k in a])
    def f(q): L=curva(q)[Dm-1]; return -(L[:,0]-np.log(np.exp(L).sum(1))).sum()+.5*(((q-P0)/SG)**2).sum()
    return minimize(f,P0,method='Nelder-Mead',options=dict(maxiter=4000,xatol=.05,fatol=.01)).x
def pares(sel,V):
    a=np.flatnonzero(y&sel); D=[];w=[]
    for k in a:
        e=k+1
        while e<len(y) and not y[e]: e+=1
        q=V[k]-V[k+1:e]; D.append(q); w+=[1/len(q)]*len(q)
    return np.concatenate(D),np.array(w)
def ajuste(sel,scal,nd):
    q=fitc(scal); V=np.c_[curva(q)[d-1],LL[nd],T,T**2]; D,w=pares(sel[st]&(tp!='Dp'),V); s=D.std(0)+1e-9
    c=LogisticRegression(C=.3,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]).coef_[0]/s; return q,V,c
def auc(v,sel):
    a=np.flatnonzero(y&sel); o=[]
    for k in a:
        e=k+1
        while e<len(y) and not y[e]: e+=1
        q=v[k+1:e]; o.append(np.mean((v[k]>q)+.5*(v[k]==q)))
    return np.array(o),st[a]
def bo(x,u,n=3000):
    k,iv=np.unique(u,return_inverse=True); S_=np.bincount(iv,x); C=np.bincount(iv); r=np.random.default_rng(1).integers(0,len(k),(n,len(k))); return np.percentile(S_[r].sum(1)/C[r].sum(1),[2.5,97.5])

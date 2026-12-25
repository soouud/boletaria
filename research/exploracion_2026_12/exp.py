# Comparación de métodos para el «cuándo». Nunca se entrena con los años examinados ni con citas del centro.
import rutas
import json,sys,time,warnings; warnings.filterwarnings('ignore')
import numpy as np, lightgbm as lgb
from datetime import date
z=np.load('tabla.npz'); X=z['X']; st=z['st']; tp=z['tp']; y=z['y']; COL=list(z['col']); M=json.load(open('meta.json'))
SP=['Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus']; J={c:i for i,c in enumerate(COL)}
yr=np.array([m['y'] for m in M]); obj=np.array([m['obj'] for m in M]); cen=np.array([m['centro'] for m in M]); pais=np.array([m['c'] for m in M]); g=np.array([m['g'] for m in M]); dd=X[:,J['doy']].astype(int)
FOLD=[(2010,2011,2012),(2013,2014),(2015,2016),(2017,2018),(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
rows=np.arange(len(y)); pos=y==1
def suav(d,w=None,bw=12):
    x=np.abs(np.asarray(d,float)[:,None]-np.arange(367)); return np.average(np.exp(-np.minimum(x,366-x)**2/(2*bw*bw)),axis=0,weights=w)
def calendario(mask,tipo='Dp'):  # época por especie, corregida con los días de comparación (gente)
    r=(tp==tipo)&mask[st]; ref=suav(dd[r&~pos]); out={}
    for s in SP: q=r&pos&(g[st]==s); out[s]=np.log(suav(dd[q])/(ref+.15/366)+1e-3)
    q=r&pos&~obj[st]; out['ayuda']=np.log(suav(dd[q])/(ref+.15/366)+1e-3) if q.any() else np.zeros(367)
    return out
def ponecal(c,i): 
    o=np.zeros(len(i)); 
    for s in SP: m=g[st[i]]==s; o[m]=c[s][dd[i[m]]]
    m=~obj[st[i]]; o[m]=c['ayuda'][dd[i[m]]]; return o
def pares(A,s,yy,w,maxn=15):  # diferencias cita - control
    ps=np.where(yy==1)[0]; D=[];W=[]
    b=np.r_[ps,len(yy)]
    for k in range(len(ps)):
        q=A[b[k]]-A[b[k]+1:b[k+1]][:maxn]; q=q[np.isfinite(q).all(1)]; D.append(q); W+=[w[ps[k]]/max(1,len(q))]*len(q)
    return np.concatenate(D),np.array(W)
def logis(A,s,yy,w,C,l1=0):
    from sklearn.linear_model import LogisticRegression
    D,W=pares(A,s,yy,w); sd=D.std(0)+1e-6; m=LogisticRegression(C=C,fit_intercept=False,max_iter=300).fit(np.r_[D/sd,-D/sd],np.r_[np.ones(len(D)),np.zeros(len(D))],np.r_[W,W]); return m.coef_[0]/sd
S0=['cal','temp normal','temp normal2','r lluvia45','r hum S1','lluvia45']
MET=[c for c in COL if c not in('doy','lat','lon',*SP)]
def prep(i,c):  # matriz con calendario y cuadrados
    A=X[i]; cal=ponecal(c,i); return A,cal
def met(score,i):  # AUC emparejado por cita
    s=st[i]; o={}; b=np.r_[np.where(y[i]==1)[0],len(i)]
    for k in range(len(b)-1):
        q=score[b[k]+1:b[k+1]]; o[s[b[k]]]=np.mean((score[b[k]]>q)+.5*(score[b[k]]==q))
    return o
def boot(a,yy,b=None,n=3000):
    a=np.asarray(a); x=a if b is None else a-np.asarray(b); u=np.unique(yy); r=np.random.default_rng(1); S=np.array([x[yy==k].sum() for k in u]); C=np.array([(yy==k).sum() for k in u]); ix=r.integers(0,len(u),(n,len(u))); t=S[ix].sum(1)/C[ix].sum(1); return x.mean(),*np.percentile(t,[2.5,97.5])

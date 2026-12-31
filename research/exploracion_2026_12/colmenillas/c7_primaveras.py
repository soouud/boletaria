# ¿distinguiría unas primaveras de otras? nota de la regla del 1-mar al 31-may en Lozoya (1.150 m)
from ev import *; F=np.load('final.npz'); q,c,t=F['q'],F['c'],float(F['t']); i,j=gc(40.88,-3.82); E0=(D0-date(1970,1,1)).days; P=np.full(N,np.nan); TT=np.full(N,np.nan)
for ch,A in(('p',P),('t',TT)):
    for f in glob.glob(f'era/{ch}_*.npy'):
        o=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[0,i,j]
        for k in np.flatnonzero(np.isfinite(a)):
            if 0<=o+k<N: A[o+k]=a[k]
import train_shadow_model as ts; D=ts._dem(); la,lo=36+i*.25,-10+j*.25; el=np.nanmean([ts._topo(D,la+a,lo+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]); TT=TT-.0065*(1150-el); r=[]
for a in range(2010,2027):
    I_=np.array([(date(a,3,1)-D0).days+k for k in range(92)]); R_=np.sqrt([np.nansum(P[n-28:n+1]) for n in I_]); m=(np.array([np.nanmean(TT[n-19:n+1]) for n in I_])-10)/5; V=np.c_[joroba(q,DOY[I_].astype(float),'fecha'),R_,m,m**2]; n_=np.minimum(1,np.exp(V@c-t)); k=n_.argmax(); r.append((n_.mean(),a)); print(a,'media',round(100*n_.mean()),'días>=60:',int((n_>=.6).sum()),'mejor día',(D0+timedelta(days=int(I_[k]))).strftime('%d-%b'),round(100*n_[k]),'| citas centro',sum(z['centro'] and z['y']==a for z in M))

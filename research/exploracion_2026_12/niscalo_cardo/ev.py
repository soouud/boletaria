from com import *; from app import dyn,PR; import json
z=np.load('tabla.npz'); X=z['X'].astype(float); B=z['B'].astype(float); st=z['st']; tp=z['tp']; y=z['y']==1; I=z['i']; d=DOY[I]; M=json.load(open('meta.json'))
g=np.array([m['g'] for m in M]); yr=np.array([m['y'] for m in M]); cen=np.array([m['centro'] for m in M]); es=np.array([m['c']=='ES' for m in M]); mal=np.zeros(len(M),bool); mal[np.unique(st[~np.isfinite(np.c_[X,B]).all(1)])]=True; g[mal]='x'; X=np.nan_to_num(X); B=np.nan_to_num(B); ob=np.array([str(m['ob']) for m in M])
from train_shadow_model import smooth
FO=[(2010,2011,2012),(2013,2014),(2015,2016),(2017,2018),(2019,2020),(2021,2022),(2023,2024),(2025,2026)]
def cal(sp,mask,bw=12):
    r=(tp=='Ds')&(g[st]==sp)&mask[st]; return np.log((smooth(d[r&y],bw)+.03/366)/(smooth(d[r&~y],bw)+.15/366))
def calfold(sp,bw=12):
    o=np.zeros(len(d))
    for f in FO: q=np.isin(yr,f); c=cal(sp,~q&~cen,bw); m=q[st]&(g[st]==sp); o[m]=c[d[m]-1]
    return o
def auc(v,sel):  # nota por cita
    a=np.flatnonzero(y&sel); o=[]; 
    for k in a:
        e=k+1
        while e<len(y) and not y[e]: e+=1
        q=v[k+1:e]; o.append(np.mean((v[k]>q)+.5*(v[k]==q)))
    return np.array(o),st[a]
def bo(x,u,ref=None,n=3000):
    x=x if ref is None else x-ref; k,iv=np.unique(u,return_inverse=True); S_=np.bincount(iv,x); C=np.bincount(iv); r=np.random.default_rng(1).integers(0,len(k),(n,len(k))); q=np.percentile(S_[r].sum(1)/C[r].sum(1),[2.5,97.5]); return x.mean(),*q
def tabla(V,sp,zona,ref=None):
    for nm,z_ in zona.items():
        for t in('Dp','Ds','A'):
            sel=(g[st]==sp)&(tp==t)&z_[st]; R={k:auc(v,sel) for k,v in V.items()}; s=next(iter(R.values()))[1]; print(f'{sp:8s}{nm:9s}{t:3s} n={len(s):4d} '+' | '.join(f'{k} {R[k][0].mean():.3f}' for k in V),end='')
            if ref:
                for a,b in ref: q=bo(R[a][0],yr[s],R[b][0]); print(f'  [{a}-{b} {q[0]:+.3f} ({q[1]:+.3f},{q[2]:+.3f})]',end='')
            print()
if __name__=='__main__': print('sin relieve o tiempo:',mal.sum(),'en España',(mal&es).sum())
ZO={'centro':cen,'resto ES':es&~cen}
if __name__=='__main__':
    from boletus_madrid.model import shadow as sh; C=sh.FEATURES.index; m=sh.load_model()
    for sp in('niscalo','cardo'):
        XX=X.copy(); XX[:,C('calendar')]=m['calendar'][0][d-1]; V={'app':dyn(B,d,PR[sp],sp),'app sin época':dyn(B,d,PR[sp],sp,gate=False),'época app':dyn(B,d,PR[sp],sp,partes=True)[1]['epoca'],'calendario':calfold(sp),'lluvia30':X[:,C('rain30')],'lluvia45':X[:,C('rain45')],'rara45':X[:,C('rare_rain45')]}
        tabla(V,sp,ZO)

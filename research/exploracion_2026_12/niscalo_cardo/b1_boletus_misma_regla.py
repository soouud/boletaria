import sys; sys.argv=['x']
from com import *; from scipy.optimize import minimize; from sklearn.linear_model import LogisticRegression; from concurrent.futures import ProcessPoolExecutor
import train_shadow_model as ts; from boletus_madrid.model import shadow as sh
z=np.load(S+'bol2/shadow_tabla.npz'); q={k:z[k] for k in z.files}; X=q['X'].astype(float); C=sh.FEATURES.index; y=q['cited']; tp=q['tp']; sp=q['sp']; yr=q['year']; cen=q['centre']; free=q['free']; d=q['doy']; es=q['spain']; st=q['st']
P0=np.array([290.,30.,30.,165.,25.,40.,np.log(.5)]); SG=np.array([25,10,10,30,10,12,.8])
def curva(p):
    x=np.arange(1,367)
    def b(m,a,c): w=(x-m+183)%366-183; return np.exp(-w**2/(2*np.where(w<0,abs(a)+5,abs(c)+5)**2))
    f=b(*p[:3])+np.exp(min(p[6],1.5))*b(*p[3:6]); return np.log(f/f.max()+.01)
ini=np.flatnonzero(y); fin=np.r_[ini[1:],len(y)]
def fitc(s,sel):
    a=[(i,e) for i,e in zip(ini,fin) if sel[i] and tp[i]=='Ds' and sp[i]==s and e-i>=31]; D=np.array([d[i:i+31] for i,_ in a])
    def f(p): L=curva(p)[D-1]; return -(L[:,0]-np.log(np.exp(L).sum(1))).sum()+.5*(((p-P0)/SG)**2).sum()
    return minimize(f,P0,method='Nelder-Mead',options=dict(maxiter=5000,xatol=.05,fatol=.01)).x
R={29:X[:,C('rain30')],45:X[:,C('rain45')]}; T=(X[:,C('temp20')]-10)/5
def ajusta(sel,nd,pool=True):
    k=np.zeros(len(d)); Q={}
    for s in range(4): Q[s]=fitc(s,sel); m=sp==s; k[m]=curva(Q[s])[d[m]-1]
    V=np.c_[k,R[nd],T,T**2]; D=[];w=[]
    for i,e in zip(ini,fin):
        if sel[i] and tp[i]!='Dp' and e-i>1: u=V[i]-V[i+1:e][:31]; D.append(u); w+=[1/len(u)]*len(u)
    D=np.concatenate(D); w=np.array(w); s=D.std(0)+1e-9; c=LogisticRegression(C=.3,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]).coef_[0]/s
    return Q,V,c
def fold(k):
    h=np.isin(yr,ts.FOLDS[k]); return h,{nd:(lambda r:r[1][h]@r[2])(ajusta(free&~cen&~h,nd)) for nd in(29,45)}
def notas(v): return np.array([np.mean((v[i]>v[i+1:e])+.5*(v[i]==v[i+1:e])) for i,e in zip(ini,fin)])
if __name__=='__main__':
    V={nd:np.zeros(len(y)) for nd in(29,45)}
    with ProcessPoolExecutor(4) as ex:
        for h,o in ex.map(fold,range(8)):
            for nd in o: V[nd][h]=o[nd]
    a=np.load(S+'bol2/app_am.npz'); ap={(int(s),t):r[1] for s,t,r in zip(a['st'],a['tp'],a['R'])}; N={nd:notas(V[nd]) for nd in V}; np.savez('b1.npz',**{str(k):v for k,v in V.items()})
    A=np.array([ap.get((int(st[i]),tp[i]),np.nan) for i in ini])
    for nm,z_ in(('centro',cen),('resto ES',es&~cen)):
        for t in('Dp','Ds','A'):
            m=(tp[ini]==t)&z_[ini]&np.isfinite(A); L=[('app',A)]+[(f'regla{nd}',N[nd]) for nd in N]; print(nm,t,m.sum(),' | '.join(f'{k} {v[m].mean():.3f}' for k,v in L),*(f'dif{nd} {ts.boot(N[nd][m],yr[ini][m],A[m])}' for nd in N))
    for s in range(4): m=(sp[ini]==s)&cen[ini]&(tp[ini]=='Ds')&np.isfinite(A); print('  ',sh.SPECIES[s],m.sum(),'app',A[m].mean().round(3),'regla45',N[45][m].mean().round(3))
    Q,_,c=ajusta(free&~cen,45); json.dump(dict(Q={sh.SPECIES[s]:Q[s].tolist() for s in Q},c=c.tolist()),open('bol_regla.json','w')); print({sh.SPECIES[s]:Q[s].round().tolist() for s in Q},c.round(3))

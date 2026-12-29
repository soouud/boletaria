from e2 import *; from scipy.optimize import minimize
# época como «jorobas»: día del pico, anchura antes, anchura después y altura. Partida y freno: las ventanas que ya tenía la app
INI={'niscalo':np.array([315.,25.,25.]),'cardo':np.array([315.,25.,25.,110.,22.,22.,np.log(.5)])}
def curva(q,sp,x=None):
    x=np.arange(1,367) if x is None else x
    def b(m,a,c): z=(x-m+183)%366-183; return np.exp(-z**2/(2*np.where(z<0,abs(a)+5,abs(c)+5)**2))
    f=b(*q[:3])+(np.exp(min(q[6],1.))*b(*q[3:6]) if len(q)>3 else 0); return np.log(f/f.max()+.01)
def conj(sp,sel):
    a=np.flatnonzero(y&(g[st]==sp)&sel[st]&(tp=='Ds')); return np.array([d[k:k+31] for k in a])
def fitc(sp,sel):
    Dm=conj(sp,sel); p0=INI[sp]; sg_=np.array([20,8,8,20,8,8,.7])[:len(p0)]
    def f(q): c=curva(q,sp); L=c[Dm-1]; return -(L[:,0]-np.log(np.exp(L).sum(1))).sum()+.5*(((q-p0)/sg_)**2).sum()
    return minimize(f,p0,method='Nelder-Mead',options=dict(maxiter=4000,xatol=.05,fatol=.01)).x
def fold6(f):
    q=np.isin(yr,f); sel=~q&~cen&free; te=q[st]; Q={s:fitc(s,sel) for s in INI}; k=np.zeros(len(d))
    for s in INI: m=g[st]==s; k[m]=curva(Q[s],s)[d[m]-1]
    o={'jorobas':k[te]}
    for nd in(45,30):
        V=feats(k,nd); D=[];w=[]
        for s in INI: a_,b_=pares((g[st]==s)&sel[st]&(tp!='Dp'),V); D.append(a_); w.append(b_/b_.sum()*400)
        D,w=np.concatenate(D),np.concatenate(w); s=D.std(0)+1e-9; c=LogisticRegression(C=.3,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]).coef_[0]/s; o[f'jorobas+tiempo{nd}']=V[te]@c
    return te,o,{s:v.round(1).tolist() for s,v in Q.items()},c.round(3).tolist()
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: Rr=list(ex.map(fold6,FO))
    P={}
    for te,o,Q,c in Rr:
        for n,v in o.items(): P.setdefault(n,np.zeros(len(y)))[te]=v
    print(Rr[0][2],Rr[5][2],Rr[0][3]); np.savez('pred6.npz',**P)
    for sp in INI: V={'app':dyn(B,d,PR[sp],sp),'cal':calfold(sp),**P}; tabla(V,sp,{'centro':cen,'España':es},[('jorobas+tiempo45','app')])

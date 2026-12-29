from e1 import *
T=(r('temp20')-10)/5
def feats(k,nd=45): return np.c_[k,r('rain45') if nd==45 else r('rain30'),T,T**2,np.clip(r('coldest14'),-12,8)]
def calL(sp,mask,bw): return cal(sp,mask,bw)
VAR={}
def fold2(a):
    sp,f=a; q=np.isin(yr,f); tr=~q&~cen; te=q[st]&(g[st]==sp); o={}
    for nm,sel,bw,nd,pool in(('todas',tr,12,45,0),('libres',tr&free,12,45,0),('libres bw20',tr&free,20,45,0),('libres 30d',tr&free,20,30,0),('libres juntas',tr&free,20,45,1),('libres juntas 30d',tr&free,20,30,1)):
        k=np.zeros(len(d)); 
        for s in('niscalo','cardo'): m=g[st]==s; k[m]=cal(s,sel,bw)[d[m]-1]
        V=feats(k,nd)
        if pool:
            D=[];w=[]
            for s in('niscalo','cardo'): a_,b_=pares((g[st]==s)&sel[st]&(tp!='Dp'),V); D.append(a_); w.append(b_/b_.sum()*400)
            D,w=np.concatenate(D),np.concatenate(w)
        else: D,w=pares((g[st]==sp)&sel[st]&(tp!='Dp'),V)
        s=D.std(0)+1e-9; c=LogisticRegression(C=.3,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]).coef_[0]/s
        o[nm]=V[te]@c; VAR[sp,nm]=c.round(3)
    return sp,te,o,{k:v.tolist() for k,v in VAR.items()} if f==FO[0] else None
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: Rr=list(ex.map(fold2,[(s,f) for s in('niscalo','cardo') for f in FO]))
    P={}
    for sp,te,o,c in Rr:
        if c: [print(k,v) for k,v in c.items() if k[0]==sp]
        for n,v in o.items(): P.setdefault(n,np.zeros(len(y)))[te]=v
    np.savez('pred2.npz',**{k.replace(' ','_'):v for k,v in P.items()})
    for sp in('niscalo','cardo'): tabla({'app':dyn(B,d,PR[sp],sp),'cal':calfold(sp),**P},sp,ZO)

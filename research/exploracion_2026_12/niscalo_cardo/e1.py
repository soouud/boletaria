from ev import *; from boletus_madrid.model import shadow as sh; from sklearn.linear_model import LogisticRegression; from concurrent.futures import ProcessPoolExecutor
C=sh.FEATURES.index; r=lambda k:X[:,C(k)]; free=np.array(['/by/' in m['lic'] or 'zero' in m['lic'] for m in M])
Fz={'lluvia45':r('rain45'),'rara45':r('rare_rain45'),'rara90':r('rare_rain90'),'lluvia15':r('rain15'),'lluvia90':r('rain90'),'temp20':r('temp20'),'temp20^2':((r('temp20')-10)/5)**2,'min10':r('tmin10'),'frio14':r('coldest14'),'humedad':B[:,48],'dias desde 30':r('since30mm')}
SETS={'cal+lluvia45':['lluvia45'],'cal+lluvia45+rara45':['lluvia45','rara45'],'cal+lluvia+frio':['lluvia45','rara45','frio14'],'cal+lluvia+temp':['lluvia45','rara45','temp20','temp20^2','frio14'],'todo':list(Fz)}
def pares(sel,V):
    a=np.flatnonzero(y&sel); D=[];w=[];n=len(y)
    for k in a:
        e=k+1
        while e<n and not y[e] and e<k+31: e+=1
        q=V[k]-V[k+1:e]; D.append(q); w+=[1/len(q)]*len(q)
    return np.concatenate(D),np.array(w)
def ajusta(sp,tr,V,C_=.3):
    sel=(g[st]==sp)&tr[st]&(tp!='Dp'); D,w=pares(sel,V); s=D.std(0)+1e-9; m=LogisticRegression(C=C_,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]); return m.coef_[0]/s
def fold(a):
    sp,f=a; q=np.isin(yr,f); tr=~q&~cen; c=cal(sp,tr); k=c[d-1]; te=q[st]&(g[st]==sp); o={}
    for n,l in SETS.items():
        V=np.c_[k,np.stack([Fz[x] for x in l],1)]; w=ajusta(sp,tr,V); o[n]=(V[te]@w); 
        if n in('cal+lluvia45+rara45',): wf=ajusta(sp,tr&free,np.c_[cal(sp,tr&free)[d-1],V[:,1:]]); o[n+' (libres)']=np.c_[cal(sp,tr&free)[d-1],V[:,1:]][te]@wf
    return sp,te,o
if __name__=='__main__':
    print('descartadas',mal.sum(),'de España',(mal&es).sum())
    with ProcessPoolExecutor(4) as ex: Rr=list(ex.map(fold,[(s,f) for s in('niscalo','cardo') for f in FO]))
    P={}
    for sp,te,o in Rr:
        for n,v in o.items(): P.setdefault(n,np.zeros(len(y)))[te]=v
    np.savez('pred1.npz',**{k.replace(' ','_'):v for k,v in P.items()})
    for sp in('niscalo','cardo'):
        print('— piezas de la app'); _,pz=dyn(B,d,PR[sp],sp,partes=True); tabla({k:v for k,v in pz.items() if k!='epoca'},sp,ZO)
        print('— alternativas'); tabla({'app':dyn(B,d,PR[sp],sp),'cal':calfold(sp),**P},sp,ZO)

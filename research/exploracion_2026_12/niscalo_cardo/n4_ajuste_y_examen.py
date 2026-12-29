from e6 import *
root=lambda q:np.sqrt(np.maximum(q,0)); r29=root(B[:,:29].sum(1)); LL=np.where(g[st]=='cardo',r29,r('rain45'))
def F7(k): return np.c_[k,LL,T,T**2]
def ajuste(sel):
    Q={s:fitc(s,sel) for s in INI}; k=np.zeros(len(d))
    for s in INI: m=g[st]==s; k[m]=curva(Q[s],s)[d[m]-1]
    V=F7(k); D=[];w=[]
    for s in INI: a_,b_=pares((g[st]==s)&sel[st]&(tp!='Dp'),V); D.append(a_); w.append(b_/b_.sum()*400)
    D,w=np.concatenate(D),np.concatenate(w); s=D.std(0)+1e-9; return Q,V,LogisticRegression(C=.3,fit_intercept=False,max_iter=300).fit(np.r_[D/s,-D/s],np.repeat([1,0],len(D)),np.r_[w,w]).coef_[0]/s
def fold7(f): q=np.isin(yr,f); Q,V,c=ajuste(~q&~cen&free); return q[st],(V@c)[q[st]]
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: Rr=list(ex.map(fold7,FO))
    v=np.zeros(len(y)); 
    for te,o in Rr: v[te]=o
    np.save('final4.npy',v); print('EXAMEN (años y centro fuera)')
    for sp in INI: V={'app':dyn(B,d,PR[sp],sp),'cal':calfold(sp),'regla':v}; tabla(V,sp,{'centro':cen,'España':es},[('regla','app')])
    Q,V,c=ajuste(~cen&free); s=V@c; out=dict(Q={k:q.tolist() for k,q in Q.items()},c=c.tolist(),top={})
    print('citas libres usadas',{sp:int((free&~cen&(g==sp)).sum()) for sp in INI}); print('curvas',{k:q.round(2).tolist() for k,q in Q.items()},'pesos',c.round(4))
    for sp in INI:
        x=s[y&(tp=='A')&(g[st]==sp)&es[st]]; t=np.percentile(x,85); out['top'][sp]=float(t); F=np.minimum(1,np.exp(x-t)); al=s[~y&(tp=='A')&(g[st]==sp)&es[st]]; ds_=s[~y&(tp=='Ds')&(g[st]==sp)&es[st]]
        pc=lambda z:np.percentile(np.minimum(1,np.exp(z-t))*100,[10,25,50,75,90]).round(); print(sp,'techo',round(t,2),'nota en días de cita',pc(x),'misma fecha otros años',pc(al),'días con buscadores',pc(ds_)); a=dyn(B,d,PR[sp],sp); print('   app hoy en días de cita',np.percentile(a[y&(tp=='A')&(g[st]==sp)&es[st]]*100,[10,25,50,75,90]).round())
    json.dump(out,open('final4.json','w'))

from ev import *; from concurrent.futures import ProcessPoolExecutor
ok=~bad; pt=np.array([m['c']=='PT' for m in M]); zona=free&~cen&ok&(es|pt|seco)
def fold(f):
    q=np.isin(yr,f); tr=~q&~cen&free&ok; te=(q&ok)[st]; o={}
    for modo in('fecha','calor'):
        for nd in LL: Q,V,c=ajuste(tr,modo,nd); o[f'{modo} {nd}']=(V@c)[te]
        o['solo '+modo]=V[:,0][te]
    return te,o
if __name__=='__main__':
    print('citas',len(M),'sin datos',bad.sum(),'| libres fuera',(free&~cen&ok).sum(),'| para elegir',zona.sum(),'| centro',(cen&ok).sum())
    P={}
    with ProcessPoolExecutor(4) as ex:
        for te,o in ex.map(fold,FO):
            for n,v in o.items(): P.setdefault(n,np.zeros(len(y)))[te]=v
    np.savez('pred.npz',**{k.replace(' ','_'):v for k,v in P.items()}); L=[]
    for k,v in P.items(): a=auc(v,(tp=='Ds')&zona[st])[0].mean(); b=auc(v,(tp=='A')&zona[st])[0].mean(); L.append(((a+b)/2,k,a,b))
    for r in sorted(L,reverse=True): print(f'{r[1]:12s} media {r[0]:.3f}  Ds {r[2]:.3f}  A {r[3]:.3f}')

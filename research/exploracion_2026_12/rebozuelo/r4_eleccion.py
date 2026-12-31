from ev import *; from concurrent.futures import ProcessPoolExecutor
ok=~bad
def fold(f):
    q=np.isin(yr,f); tr=~q&~cen&free&ok; te=(q&ok)[st]; o={}; sc={'R1':tr,'R2':tr&seco}
    for r,s in sc.items():
        for nd in LL:
            Q,V,c=ajuste(tr if r=='R1' else tr&seco,s,nd); o[f'{r} {nd}']=(V@c)[te]
        o['cal '+r]=V[:,0][te]
    return te,o
if __name__=='__main__':
    print('citas',len(M),'sin datos',bad.sum(),'| libres fuera',(free&~cen&ok).sum(),'de verano seco',(free&~cen&ok&seco).sum(),'| centro',(cen&ok).sum(),'secos en centro',(seco&cen).sum())
    P={}
    with ProcessPoolExecutor(4) as ex:
        for te,o in ex.map(fold,FO):
            for n,v in o.items(): P.setdefault(n,np.zeros(len(y)))[te]=v
    np.savez('pred.npz',**{k.replace(' ','_'):v for k,v in P.items()})
    zo=free&~cen&ok&seco; print('ELEGIR: libres, fuera del centro, verano seco')
    for t in('Ds','A'):
        for k,v in P.items(): a,_=auc(v,(tp==t)&zo[st]); print(t,k,len(a),round(a.mean(),3))

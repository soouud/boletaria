import rutas
from corre import *; import pickle; t=time.time()
W=('lgb','rf','mlp'); parte=sys.argv[1]
if __name__=='__main__':
    if parte=='datos': T=[(k,c,q,W,1,0) for q in('España','+ Francia, Italia y Portugal','+ otras setas','todo') for c in('AD','Ds') for k in range(8) if not(c=='Ds' and q in('+ otras setas','todo'))]
    else: T=[(k,'AD','España',('lgb','mlp'),f,s) for f in(.1,.25,.5,1) for k in range(8) for s in range(1)]
    with ProcessPoolExecutor(int(sys.argv[2])) as ex: R=junta(ex.map(tarea,T,chunksize=1))
    pickle.dump(R,open(f'e2_{parte}.pkl','wb'))
    for q,f in dict.fromkeys((k[0],k[1]) for k in R):
        for tipo in('Dp','Ds','A'):
            if (q,f,tipo,'calendario') in R: print(f'\n{q} · {f} · {tipo}'); imprime(R,q,f,tipo)
    print(round(time.time()-t),'s')

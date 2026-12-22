import rutas
from corre import *; t=time.time()
W=('lin','lgb','rf','mlp')
if __name__=='__main__':
    T=[(k,'Dp','España',W,1,0) for k in range(8)]+[(k,'Ds','España',W,1,0) for k in range(8)]
    with ProcessPoolExecutor(4) as ex: R=junta(ex.map(tarea,T))
    for tipo,n in(('Dp','días con gente (plantas)'),('Ds','días con buscadores de setas')): print('\n'+n); imprime(R,'España',1,tipo)
    import pickle; pickle.dump(R,open('e1.pkl','wb')); print(round(time.time()-t),'s')

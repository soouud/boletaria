# Modelo aprendido con ERA5, con estaciones y con las dos cosas (mismas citas, mismos días)
import rutas
import exp, corre, sys, pickle, time; from corre import *
z2=np.load('tabla_am.npz'); sel=np.isin(st,np.unique(z2['st'])); assert (st[sel]==z2['st']).all() and (y[sel]==z2['y']).all() and (X[sel][:,J['doy']]==z2['X'][:,J['doy']]).all()
XA=X.copy(); XA[sel]=z2['X']
def t8(a):
    k,q,c=a
    if q=='era': corre.X=exp.X=X
    elif q=='estaciones': corre.X=exp.X=XA
    else:
        mt=[c for c in MET if c not in('alt','pend','umbria','este','cresta','rugoso','verdor reciente','verdor año anterior') and np.abs(X[sel][:2000,J[c]]-XA[sel][:2000,J[c]]).max()>1e-6]
        corre.X=exp.X=np.column_stack([X,XA[:,[J[m] for m in mt]]])
        if 'EXTRA' not in globals():
            globals()['EXTRA']=1
            for i,m in enumerate(mt): J['am '+m]=len(COL)+i
            corre.MET=MET+['am '+m for m in mt]
    r=corre.tarea((k,c,'España',('lgb','mlp','rf'),1,0)); return (k,c,q,(),1,0),r[1]
if __name__=='__main__':
    t=time.time(); 
    with ProcessPoolExecutor(4,max_tasks_per_child=1) as ex: R=junta(ex.map(t8,[(k,q,c) for q in('era','estaciones','ambos') for c in('AD','Ds') for k in range(8)]))
    pickle.dump(R,open('e8.pkl','wb'))
    for tipo in('Dp','Ds','A'):
        print('\n',tipo)
        for n in('sencillo (6 variables)','árboles potenciados (LightGBM)','red neuronal','mezcla de todos'):
            b=R['era',1,tipo,n]; ids=np.array(sorted(b)); r=np.array([b[i] for i in ids])
            for q in('era','estaciones','ambos'):
                v=np.array([R[q,1,tipo,n][i] for i in ids]); l=f'  {n:32s} {q:11s}'
                for nm,m in(('resto',~cen[ids]),('centro',cen[ids])): a=boot(v[m],yr[ids][m]); d=boot(v[m],yr[ids][m],r[m]); l+=f' | {nm} {a[0]:.3f} [{a[1]:.3f}-{a[2]:.3f}] dif {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}]'
                print(l)
    print(round(time.time()-t),'s')

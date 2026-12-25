import rutas
import corre; from corre import *; import pickle
def grupo(c):
    if 'verdor' in c: return 'satélite'
    if 'hum S' in c or 'balance' in c: return 'humedad del suelo'
    if 'lluvia' in c and 'normal' not in c or 'dias ' in c: return 'lluvia'
    if 'sequedad' in c or 'sol 15' in c or 'nieve' in c or 'amplitud' in c: return 'aire, sol y nieve'
    if c in('temp normal','lluvia normal'): return 'clima normal'
    if any(k in c for k in('temp','max','min','suelo')): return 'temperatura del año'
    return None
GR=['lluvia','humedad del suelo','temperatura del año','aire, sol y nieve','satélite','clima normal']
def t3(a):
    k,q=a; X0=corre.X; 
    if q!='nada':
        X1=X0.copy(); X1[:,[i for i,c in enumerate(COL) if grupo(c)==q]]=0; corre.X=X1; import exp; exp.X=X1
    r=corre.tarea((k,'AD','España',('lgb','mlp'),1,0)); import exp; corre.X=X0; exp.X=X0; return (k,'AD','sin '+q,(),1,0),r[1]
if __name__=='__main__':
    t=time.time(); print({g:sum(grupo(c)==g for c in COL) for g in GR})
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R=junta(ex.map(t3,[(k,q) for q in['nada']+GR for k in range(8)]))
    pickle.dump(R,open('e3.pkl','wb')); 
    for tipo in('A','Dp'):
        print('\n',tipo)
        for q in['nada']+GR:
            o=R['sin '+q,1,tipo,'mezcla de todos'] if ('sin '+q,1,tipo,'mezcla de todos') in R else None; b=R['sin nada',1,tipo,'mezcla de todos']; ids=np.array(sorted(b)); v=np.array([o[i] for i in ids]); r=np.array([b[i] for i in ids]); d=boot(v,yr[ids],r); print(f'  sin {q:22s} {v.mean():.3f}  cambio {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}]')
    print(round(time.time()-t),'s')

# Nota del modelo congelado para todas las filas, sin los años examinados, y observador de cada cita
import rutas,sys
import numpy as np,json,os; from concurrent.futures import ProcessPoolExecutor
os.environ['BOLETARIA_EXPLORACION']=os.getcwd(); import train_shadow_model as t; from boletus_madrid.model import shadow as sh
def f(k):
    d=np.load('shadow_tabla.npz'); held=np.isin(d['year'],t.FOLDS[k]); tr=d['free']&~d['centre']&~held&(d['tp']!='A'); cal=t.fit_calendar(d['doy'],d['cited'],d['sp'],tr); m=t.fit(t.with_calendar(d['X'][tr],cal,d['sp'][tr],d['doy'][tr]),d['cited'][tr],seeds=2)
    e=d['spain']; X=t.with_calendar(d['X'][e],cal,d['sp'][e],d['doy'][e]); return sh.raw_score(m,X).astype(np.float32),X[:,t.C('calendar')].astype(np.float32)
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(f,range(8)))
    d=np.load('shadow_tabla.npz'); e=d['spain']; M=json.load(open('meta.json')); ob={}
    for r in json.load(open('citas.json')): ob[(r['g'],r['iso'],round(r['lat'],5),round(r['lon'],5))]=r.get('ob')
    who=np.array([str(ob.get((M[s]['g'],M[s]['iso'],round(M[s]['lat'],5),round(M[s]['lon'],5))) or f'anonimo{s}') for s in d['st'][e]]); _,u=np.unique(who,return_inverse=True)
    np.savez('fed.npz',nota=np.stack([r[0] for r in R]),cal=np.stack([r[1] for r in R]),X=d['X'][e],u=u,**{k:d[k][e] for k in('cited','st','tp','year','sp','centre')}); 
    c=d['cited'][e]&(d['tp'][e]=='A')&~d['centre'][e]; n=np.bincount(u[c]); n=n[n>0]; print('usuarios',len(n),'citas',n.sum(),'mediana por usuario',np.median(n),'con 1 sola',(n==1).sum(),'los 10 mayores suman',np.sort(n)[-10:].sum())

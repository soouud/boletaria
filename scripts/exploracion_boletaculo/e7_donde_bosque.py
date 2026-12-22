# Lo mismo, frente a puntos al azar a 1-25 km: ¿separa la fórmula un buen monte de un sitio cualquiera?
import rutas
import re; s=open(rutas.AQUI/'e5_donde.py').read().split("if __name__=='__main__':")
s0=s[0].replace("T,C=d['T'],d['C']","T=d['T']; z=json.load(open('azar.json')); C=z['C']; [t.update(ctrl=a) for t,a in zip(T,z['azar'])]").replace("len(t['ctrl'])>=5","len(t['ctrl'])>=3")
exec(s0+'\nr=np.random.default_rng(1); ub=np.array([f"{int(t[\'lat\']*4)},{int(t[\'lon\']*4)}" for t in T])\ndef bo(x,b,m):\n    k=m&np.isfinite(x); d=x if b is None else x-b; u,iv=np.unique(ub[k],return_inverse=True); S=np.bincount(iv,d[k]); N0=np.bincount(iv); ix=r.integers(0,len(u),(2000,len(u))); return d[k].mean(),*np.percentile(S[ix].sum(1)/N0[ix].sum(1),[2.5,97.5]),k.sum()\n')
# y solo contra puntos al azar que son bosque
print('\n--- solo puntos al azar CON árboles'); grupos=[(i,np.array([k for k in c if XC[k,NM.index('arbolado')]>0],int)) for i,c in grupos]; grupos=[(i,c) for i,c in grupos if len(c) and XT[i,NM.index('arbolado')]>0]; print('citas con árboles',len(grupos))
res={'tabla de árboles (como la app)':ev(lambda i,c:(arb(T[i],SG[i]),np.array([arb(C[k],SG[i]) for k in c]))),'fórmula de sitio de la app*':ev(lambda i,c:(app(T[i],XT[i],SG[i]),np.array([app(C[k],XC[k],SG[i]) for k in c]))),}
for n,c in {'árbol + relieve + clima':TRE+REL+CLI,'todo':NM}.items(): res[n]=cruz(c,'lin')
for n,x in res.items(): print(f'{n:34s}',*[f'{v:.3f}' for v in bo(x,None,np.ones(len(T),bool))],'| centro',*[f'{v:.3f}' for v in bo(x,None,cen)])

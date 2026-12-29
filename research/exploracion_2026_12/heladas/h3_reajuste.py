from rutas_heladas import RP, AEMET
import numpy as np,json
R=np.load('pares.npy'); n=R[:,0].astype(int); dia=R[:,10].astype(int); C=json.load(open(str(RP)+'/config/orographic_calibration.json'))['zones']; OLD=json.load(open(str(RP)+'/data/validation/orographic_calibration_study.json'))['calibrated_params']; zz=list(C); v22=np.array([C[z]['tmin_offset_c'] for z in zz]); old=np.array([OLD[z]['tmin_offset_c'] for z in zz])
ob=R[:,5]; ok=np.isfinite(ob); pr=R[:,2]
def aj(sel,prior,k):  # desplazamiento por comarca, frenado hacia el previo; k = días equivalentes del previo
    o=np.zeros(8)
    for j in range(8):
        s=sel&ok&(n==j); e=(ob-pr)[s]; m=len(np.unique(dia[s])); o[j]=(m*np.median(e)+k*prior[j])/(m+k)
    return o
B=dia//10  # bloques de 10 días, alternos con hueco
F={'mitades':[dia<40,dia>=40],'bloques':[(B%2)==0,(B%2)==1]}
def ev(p,s):
    o=ob[s]<=0; q=p[s]<=0; return f'heladas {100*(o&q).sum()/o.sum():.0f} % avisos buenos {100*(o&q).sum()/max(q.sum(),1):.0f} % F1 {2*(o&q).sum()/(o.sum()+q.sum()):.2f} error {np.abs(p[s]-ob[s]).mean():.2f} sesgo {(p[s]-ob[s]).mean():+.2f}'
print('sin   ',ev(pr,ok)); print('v2.2  ',ev(pr+v22[n],ok)); print('2025  ',ev(pr+old[n],ok))
for nm,Fs in F.items():
    for pn,prior in(('cero',np.zeros(8)),('2025',old)):
        for k in(0,20,40):
            p=np.full(len(pr),np.nan)
            for s in Fs: p[s]=(pr+aj(~s,prior,k)[n])[s]
            print(f'reajuste {nm:8s} previo {pn} k={k:2d}',ev(p,ok))
print('final k=40 previo 2025',dict(zip(zz,aj(ok,old,40).round(2))))
rng=np.random.default_rng(1); 
def d(a,b):
    o=ob[ok]<=0; A,Bb=(a[ok]<=0)&o,(b[ok]<=0)&o; r=[]
    for _ in range(1000): w=np.bincount(rng.integers(0,8,8),minlength=8)[(dia//10)[ok]]; r.append(100*(w*A).sum()/max((w*o).sum(),1)-100*(w*Bb).sum()/max((w*o).sum(),1))
    return np.percentile(r,[2.5,97.5]).round()
print('2025 menos v2.2, heladas detectadas, IC95',d(pr+old[n],pr+v22[n]))

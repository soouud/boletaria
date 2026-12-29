from rutas_heladas import RP, AEMET
import io,contextlib,json,numpy as np
with contextlib.redirect_stdout(io.StringIO()): from h3_reajuste import *
p=np.full(len(pr),np.nan); 
for s in F['bloques']: p[s]=(pr+np.clip(aj(~s,old,20),-2.2,1.4)[n])[s]
rng=np.random.default_rng(2); bl=(dia//10)[ok]; o=ob[ok]<=0
def ic(f): return np.percentile([f(np.bincount(rng.integers(0,8,8),minlength=8)[bl]) for _ in range(2000)],[2.5,97.5])
det=lambda q:(lambda w:100*(w*((q[ok]<=0)&o)).sum()/max((w*o).sum(),1)); err=lambda q:(lambda w:(w*np.abs(q[ok]-ob[ok])).sum()/w.sum())
out={}
for nm,q in(('sin corrección',pr),('v2.2',pr+v22[n]),('nueva, en días no vistos',p)):
    w=np.ones(ok.sum()); a=dict(heladas_detectadas_pct=round(det(q)(w)),ic95=ic(det(q)).round().tolist(),avisos_acertados_pct=round(100*((q[ok]<=0)&o).sum()/(q[ok]<=0).sum()),error_minima_c=round(err(q)(w),2),error_ic95=ic(err(q)).round(2).tolist()); out[nm]=a; print(nm,a)
g=lambda w:det(p)(w)-det(pr+v22[n])(w); print('nueva-v2.2 heladas',ic(g).round(),'error',ic(lambda w:err(p)(w)-err(pr+v22[n])(w)).round(2),'n heladas',int(o.sum()),int(ok.sum())); out['diferencia_heladas_ic95']=ic(g).round().tolist(); out['n']=[int(o.sum()),int(ok.sum())]; json.dump(out,open('final.json','w'),ensure_ascii=False)

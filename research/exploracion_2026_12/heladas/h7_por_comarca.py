from rutas_heladas import RP, AEMET
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from h6_cifras_finales import *
f1=lambda a,b:round(2*(a&b).sum()/max(a.sum()+b.sum(),1),2)
for j,z in enumerate(zz):
    s=ok&(n==j); o_=ob[s]<=0; a,b,c=pr[s]<=0,(pr+v22[n])[s]<=0,p[s]<=0; print(f'{z:20s} heladas {o_.sum():3d} detecta sin {100*(o_&a).sum()/max(o_.sum(),1):.0f} v2.2 {100*(o_&b).sum()/max(o_.sum(),1):.0f} nueva {100*(o_&c).sum()/max(o_.sum(),1):.0f} | F1 {f1(o_,a)} {f1(o_,b)} {f1(o_,c)} | error {np.abs(pr[s]-ob[s]).mean():.2f} {np.abs((pr+v22[n])[s]-ob[s]).mean():.2f} {np.abs(p[s]-ob[s]).mean():.2f}')
print('F1 total',f1(o,pr[ok]<=0),f1(o,(pr+v22[n])[ok]<=0),f1(o,p[ok]<=0))
for k in(5,6,7): s=ok&(R[:,1]==k); print(k,[round(float(np.abs(q[s]-ob[s]).mean()),2) for q in(pr,p)])

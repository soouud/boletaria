import sys; sys.argv=['x']
from b1_boletus_misma_regla import *; import app; from app import dyn,PR; from numpy.lib.stride_tricks import sliding_window_view as sw; import run_honest_validation as hv
for s in sh.SPECIES: app.FCC[s]=60.
Q=np.load(S+'bol2/puntos.npz'); row={int(s):i for i,s in enumerate(Q['sid'])}; m=json.load(open(S+'bol2/meta.json')); has=np.isin(st,list(row)); ok=has&(tp!='x')
# día de cada fila
al=np.load(S+'bol2/tabla_am.npz'); idx=np.full(len(d),-1); mt=[r['y'] for r in m]
# en Dp y Ds el día es del mismo año que la cita; en A está en tabla_am
s0=np.array([(date(a,1,1)-D0).days for a in range(2009,2028)]); nA=tp!='A'; idx[nA]=s0[np.array(mt)[st[nA]]-2009]+d[nA]-1; a=al['tp']=='A'; k=np.flatnonzero(tp=='A'); assert (st[k]==al['st'][a]).all(); idx[k]=al['i'][a]
P,T_,SM,SO=Q['am_P'],Q['am_T'],Q['SM'],Q['ST']; F=np.full(len(d),np.nan); ix=np.flatnonzero(ok&(idx>=60)); r=np.array([row[int(s)] for s in st[ix]]); j=idx[ix]
B=np.empty((len(ix),50),np.float32); 
for h in range(46): B[:,h]=P[r,j-h]
so=np.stack([SO[r,j-h]+.6*(T_[r,j-h]-Q['era_T'][r,j-h]) for h in range(5)]); B[:,46]=so.mean(0); B[:,47]=so.min(0); B[:,48]=SM[r,j]; B[:,49]=1.5
B=np.nan_to_num(B)
for s in range(4): q=sp[ix]==s; F[ix[q]]=dyn(B[q],d[ix[q]],PR[sh.SPECIES[s]],sh.SPECIES[s],gate=False)
v=np.isfinite(F); print('filas',v.sum()); 
from boletus_madrid.model.suitability import compute_season_gate as csg
WN=[[166,334],[121,334],[135,334],[121,319]]; G=np.array([[csg(q,[w]) for q in range(1,367)] for w in WN]); Z={'ventana':np.nan_to_num(F)*G[sp,d-1]}
N0=notas(np.nan_to_num(F))
for nm,z_ in(('centro',cen),('resto ES',es&~cen)):
    for t in('Dp','Ds','A'):
        k=(tp[ini]==t)&z_[ini]&v[ini]; print(nm,t,k.sum(),'app',N0[k].mean().round(3),{c:(notas(np.nan_to_num(Z[c]))[k].mean().round(3),ts.boot(notas(np.nan_to_num(Z[c]))[k],yr[ini][k],N0[k])[1]) for c in Z})
for s in range(4):
    c=ini[(sp[ini]==s)&cen[ini]&(tp[ini]=='A')]; print(sh.SPECIES[s],'citas del centro que quedan con puerta <0,5:',int((G[s,d[c]-1]<.5).sum()),'a cero:',int((G[s,d[c]-1]==0).sum()),'de',len(c)); k=(sp[ini]==s)&cen[ini]&(tp[ini]=='Ds')&v[ini]; print('   Ds',N0[k].mean().round(3),'->',notas(Z['ventana'])[k].mean().round(3))

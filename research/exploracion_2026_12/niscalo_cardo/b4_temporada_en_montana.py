import sys; sys.argv=['x']
from b1_boletus_misma_regla import *; import collections
t=np.load(S+'bol2/tabla.npz'); col=list(t['col']); a=np.full(int(max(t['st'].max(),st.max()))+1,np.nan); a[t['st']]=t['X'][:,col.index('alt')]; al=a[st]; mes=lambda D:(date(2025,1,1)+timedelta(days=int(min(D,365))-1)).strftime('%d-%m')
def dec(x): return np.bincount((x-1)//10,minlength=37)
for s in range(4):
    b=(sp==s)&~cen&(al>=700); c=b&y&(tp=='A'); cf=c&free; ce=(sp==s)&cen&y&(tp=='A'); print('\n',sh.SPECIES[s],'montaña fuera del centro',c.sum(),'libres',cf.sum(),'| centro',ce.sum(),'altitud centro',np.nanpercentile(al[ce],[10,50,90]).round())
    for nm,k,cc in(('todas',b,c),('libres',b&free,cf)):
        g=b&~y&(tp=='Ds'); w=ts.smooth(d[cc],10)/(ts.smooth(d[g],10)+.15/366); w=w/np.sort(w)[-15:].mean(); on=np.flatnonzero(w>=.15)+1; seg=[(x[0],x[-1]) for x in np.split(on,np.flatnonzero(np.diff(on)>1)+1) if len(x)>7]; print('  ',nm,[(int(p),int(q),mes(p),mes(q)) for p,q in seg])
    print('   meses montaña',np.bincount([(date(2025,1,1)+timedelta(days=int(min(x,365))-1)).month for x in d[c]],minlength=13)[1:].tolist()); print('   meses centro ',np.bincount([(date(2025,1,1)+timedelta(days=int(min(x,365))-1)).month for x in d[ce]],minlength=13)[1:].tolist())

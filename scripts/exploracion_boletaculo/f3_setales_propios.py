# ¿Ayudan los setales propios a adivinar la siguiente cita de la misma persona?
import rutas
import io,contextlib
s=open(rutas.AQUI/'e5_donde.py').read().split("if __name__=='__main__':")[0]
with contextlib.redirect_stdout(io.StringIO()): exec(s)
P=[t.get('ob') for t in T]; day=[t['iso'] for t in T]; La=np.array([t['lat'] for t in T]); Lo=np.array([t['lon'] for t in T]); CL=np.array([[c['lat'],c['lon']] for c in C]); tree=lambda r:(r['mfe'] or {}).get('nom_sp1')
TT=[tree(t) for t in T]; TC=np.array([tree(c) or '' for c in C]); vac=('Sin especie arbórea','',None)
km=lambda a,b,A,B:np.hypot((A-a)*111.2,(B-b)*111.2*np.cos(np.radians(a)))
def local(prev,la,lo): return max(np.exp(-(km(la,lo,La[j],Lo[j])*1000)**2/(2*180**2)) for j in prev)
def par(prev,x,ar): 
    b=0.
    for j in prev:
        if TT[j]!=ar or ar in vac: continue
        b=max(b,np.exp(-(XT[j,0]-x[0])**2/(2*140**2))*np.exp(-(XT[j,2]-x[2])**2/(2*.55**2)))
    return b
FN={'fórmula de la app':lambda f,l,p:f,'+ cerca de tus setales':lambda f,l,p:f+(1-f)*.45*l,'+ sitios parecidos a tus setales':lambda f,l,p:f+(1-f)*.45*p,'+ las dos cosas':lambda f,l,p:f+(1-f)*.45*max(l,p)}
def corre(prevs,filtro):
    O={n:[] for n in FN}; W=[]
    for i,c in grupos:
        pv=prevs[i]
        if not pv: continue
        d=min(km(La[i],Lo[i],La[j],Lo[j]) for j in pv)
        if not filtro(d): continue
        r=[(app(T[i],XT[i],SG[i]),local(pv,La[i],Lo[i]),par(pv,XT[i],TT[i]))]+[(app(C[k],XC[k],SG[i]),local(pv,CL[k,0],CL[k,1]),par(pv,XC[k],TC[k])) for k in c]
        for n,f in FN.items(): v=np.array([f(*q) for q in r]); O[n].append(np.mean((v[0]>v[1:])+.5*(v[0]==v[1:])))
        W.append(P[i])
    return O,np.array(W)
propios={i:[j for j in range(len(T)) if P[j]==P[i] and P[i] and SG[j]==SG[i] and day[j]<day[i]] for i in range(len(T))}
g=np.random.default_rng(1); ajenos={}
for i in range(len(T)):
    n=len(propios[i]); 
    if not n: ajenos[i]=[]; continue
    q=[j for j in range(len(T)) if P[j]!=P[i] and SG[j]==SG[i] and day[j]<day[i] and km(La[i],Lo[i],La[j],Lo[j])<25]; ajenos[i]=list(g.permutation(q)[:n])
def b(v,w,r=None):  # cada persona pesa como mucho 5 citas; margen por personas
    v=np.array(v); v=v if r is None else v-np.array(r); u,iv=np.unique(w,return_inverse=True); n=np.bincount(iv); m=np.bincount(iv,v)/n; pe=np.minimum(n,5); I=g.integers(0,len(u),(3000,len(u))); return (m*pe).sum()/pe.sum(),*np.percentile((m*pe)[I].sum(1)/pe[I].sum(1),[2.5,97.5])
R={}
for nm,pr in(('SUS setales',propios),('setales de OTRA persona a <25 km',ajenos)):
    for tt,f in(('todas las citas',lambda d:True),('solo sitios nuevos, a >1 km de los conocidos',lambda d:d>1)):
        O,w=corre(pr,f); print(f'\n{nm} · {tt}: {len(w)} citas de {len(set(w))} personas'); ref=O['fórmula de la app']
        for n,v in O.items(): a=b(v,w); d=b(v,w,ref); R.setdefault(f'{nm} · {tt}',{})[n]=dict(auc=round(a[0],3),ic95=[round(a[1],3),round(a[2],3)],mejora=round(d[0],3),ic95_mejora=[round(d[1],3),round(d[2],3)],citas=len(w),personas=len(set(w))); print(f'  {n:34s} {a[0]:.3f} [{a[1]:.3f}-{a[2]:.3f}]  mejora {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}]')
json.dump(R,open('setal.json','w'),indent=1,ensure_ascii=False)

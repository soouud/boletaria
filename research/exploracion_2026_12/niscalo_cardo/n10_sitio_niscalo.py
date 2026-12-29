from com import *; import collections; import train_shadow_model as ts; from app import PR; from boletus_madrid.model.suitability import smooth_trapezoid as tz
os.chdir(S+'nc'); q=json.load(open('sitios.json')); T,Z=q['T'],q['Z']; print('con mapa',sum('mfe' in t and t['mfe'] is not None for t in T),sum('uso' in t and t['uso'] is not None for t in T),'azar',sum(('mfe' in z and z['mfe'] is not None) or ('uso' in z and z['uso'] is not None) for z in Z),len(Z))
D=ts._dem(); C=[c for c in json.load(open(S+'bol2/donde.json'))['C'] if c['mfe'] is not None and 'Lactarius' not in (c['sp'] or '')]; print('otras setas',len(C))
N=[t for t in T if t['g']=='niscalo' and t.get('mfe')]; ZN=[z for z in Z if T[z['de']]['g']=='niscalo' and z.get('mfe') is not None]
co=collections.Counter; print('níscalos por árbol',co(t['mfe']['nom_sp1'] for t in N).most_common(12)); print('otras setas',co(c['mfe'].get('nom_sp1') for c in C).most_common(12)); print('azar',co(z['mfe'].get('nom_sp1') for z in ZN).most_common(8))
for L in(N,C,ZN):
    for r in L: r['x']=ts._topo(D,r['lat'],r['lon'])+[float(r['mfe'].get('nm_fccarb') or 0),float(r['mfe'].get('nm_hmmat') or 0),float(r['mfe'].get('nm_o1') or 0),float(r['mfe'].get('id_e1') or 0)]
NM=['altitud','pendiente','umbría','este','cresta','rugoso','cobertura','matorral','ocupación','edad']
pino=lambda r:str(r['mfe'].get('nom_sp1') or '').startswith('Pinus') or str(r['mfe'].get('nom_sp2') or '').startswith('Pinus')
la=np.array([c['lat'] for c in C]); lo=np.array([c['lon'] for c in C])
def comp(L,K,f,kl,ko,mx=25):  # AUC medio de f(cita) frente a los K a menos de mx km
    o=[];w=[]
    for i,t in enumerate(L):
        j=np.flatnonzero(np.hypot((kl-t['lat'])*111.2,(ko-t['lon'])*111.2*np.cos(np.radians(t['lat'])))<mx)
        if len(j)<5: continue
        a=f(t); b=np.array([f(K[k]) for k in j]); 
        if not np.isfinite(a): continue
        b=b[np.isfinite(b)]; o.append(np.mean((a>b)+.5*(a==b))); w.append((round(t['lat']*2),round(t['lon']*2)))
    o=np.array(o); u,iv=np.unique(np.array(w),axis=0,return_inverse=True); iv=iv.ravel(); S_,n=np.bincount(iv,o),np.bincount(iv); r=np.random.default_rng(1).integers(0,len(u),(2000,len(u))); e=np.percentile(S_[r].sum(1)/n[r].sum(1),[2.5,97.5]); return f'{o.mean():.2f} ({e[0]:.2f}-{e[1]:.2f}) n={len(o)}'
P=PR['niscalo']; SP={'Pinus sylvestris':21,'Pinus pinaster':26,'Pinus nigra':25,'Pinus pinea':23,'Pinus halepensis':24,'Pinus uncinata':22,'Pinus radiata':28}
def app(r):
    x=r['x']; h=P['preferred_tree_species'].get(SP.get(r['mfe'].get('nom_sp1')),0.); v=lambda a,k,l=None:float(tz(np.array([a]),*( (P[k]['min'],P[k]['opt_low'],P[k]['opt_high'],P[k]['max']) if l is None else l))[0])
    e=v(x[0],'elevation_m'); s=v(x[1],'',(-1.,0.,P['slope_deg']['opt_high'],P['slope_deg']['max'])); c=v(x[6],'fcc_percent')
    return 0. if min(h,e,s)<=.01 else max(h,1e-6)**.3*max(e,1e-6)**.16*max(c,1e-6)**.16*max(s,1e-6)**.08
CP=[c for c in C if pino(c)]; ZP=[z for z in ZN if pino(z)]; NP=[t for t in N if pino(t)]; print('en pinar: níscalos',len(NP),'otras',len(CP),'azar',len(ZP))
lp,lq=np.array([c['lat'] for c in CP]),np.array([c['lon'] for c in CP]); zl,zo=np.array([z['lat'] for z in ZP]),np.array([z['lon'] for z in ZP])
print('APP frente a otras setas',comp(N,C,app,la,lo),'| en pinar, otras setas',comp(NP,CP,app,lp,lq),'| en pinar, al azar',comp(NP,ZP,app,zl,zo))
for i,n in enumerate(NM): print(f'  {n:11s} pinar vs otras setas',comp(NP,CP,lambda r:r['x'][i],lp,lq),'| vs azar',comp(NP,ZP,lambda r:r['x'][i],zl,zo))
for s in SP: print('  ',s,comp(NP,CP,lambda r:float(r['mfe'].get('nom_sp1')==s),lp,lq),'| vs azar',comp(NP,ZP,lambda r:float(r['mfe'].get('nom_sp1')==s),zl,zo))
json.dump(dict(N=N,C=C,Z=ZN),open('w3.json','w'))

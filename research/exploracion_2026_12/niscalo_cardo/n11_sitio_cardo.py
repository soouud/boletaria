from com import *; import collections; import train_shadow_model as ts
os.chdir(S+'nc'); q=json.load(open('sitios.json')); T,Z=q['T'],q['Z']; co=collections.Counter; D=ts._dem()
A=[t for t in T if t['g']=='cardo' and t.get('uso')]; B=[z for z in Z if T[z['de']]['g']=='cardo' and z.get('uso')]; nA=[t for t in T if t['g']=='cardo' and t.get('uso')=={}]; print(len(A),'sin polígono',len(nA),'azar',len(B))
for k in('nb_claifin','nb_tipestr'):
    a=co(t['uso'][k] for t in A); b=co(z['uso'][k] for z in B); print('\n',k)
    for c,n in a.most_common(12): print(f'  {str(c)[:52]:52s} cardo {100*n/len(A):4.0f} %  azar {100*b[c]/len(B):4.0f} %  x{(n/len(A))/max(b[c]/len(B),1e-3):.1f}')
f=lambda r:ts._topo(D,r['lat'],r['lon']); a=np.array([f(t) for t in A]); by={}
for z in B: by.setdefault(z['de'],[]).append(f(z))
ix=[i for i,t in enumerate(T) if t['g']=='cardo' and t.get('uso')]; o=[]
for i,x in zip(ix,a):
    if i in by: y=np.array(by[i]); o.append(np.nanmean((x>y)+.5*(x==y),0))
print('altitud, pendiente, umbría, este, cresta, rugoso (cita > azar):',np.nanmean(o,0).round(2),len(o)); print('altitud de las citas',np.nanpercentile(a[:,0],[5,25,50,75,95]).round(),'pendiente',np.nanpercentile(a[:,1],[50,90]).round(1),'arbolado',np.percentile([float(t['uso'].get('nm_fccarb') or 0) for t in A],[25,50,75,90]))
# níscalo en las comarcas: ¿a qué distancia del pinar están los que caen fuera?
from scipy.ndimage import distance_transform_edt as edt; from boletus_madrid.model.engine import MultiZoneEngine; from boletus_madrid.geo.crs import wgs84_to_utm30n
R=[r for r in json.load(open('citas_setas.json')) if (r['unc'] or 1e9)<=250]; eng=MultiZoneEngine(); g=np.random.default_rng(1)
for z,e in eng.engines.items():
    m=np.rint(e.static['host_id'])==1; dd=edt(~m)*e.grid.resolution_m; bg=dd[~m]; u=[]
    for r in R:
        x,y=wgs84_to_utm30n(r['lon'],r['lat']); i,j=e.grid.xy_to_rowcol(float(x),float(y)); i,j=int(round(float(i))),int(round(float(j)))
        if r['g']=='niscalo' and 0<=i<e.grid.height and 0<=j<e.grid.width: u.append(int(dd[i,j]))
        if r['g']=='cardo' and 0<=i<e.grid.height and 0<=j<e.grid.width: print('   cardo en',z,'pasto',int(e.static['open_habitat_id'][i,j]),'arbolado',int(e.static['fcc_pct'][i,j]),'unc',r['unc'])
    if u: print(z,e.grid.resolution_m,'m; distancia al pinar de cada níscalo',sorted(u),'| terreno sin pinar a <=100 m:',round(float((bg<=100).mean()),2))

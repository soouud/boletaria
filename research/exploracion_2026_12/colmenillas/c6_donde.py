from com import *; import urllib.request,urllib.parse,time,collections; from concurrent.futures import ThreadPoolExecutor
import train_shadow_model as ts; os.chdir(S+'mor')
B='https://iepnb.gob.es/geoserver/foto_fija_mfe/ows?'; K=['nm_fccarb','nom_sp1','nm_o1','nom_e1','nom_sp2']
def one(r):
    p=dict(service='WFS',version='2.0.0',request='GetFeature',typeNames='foto_fija_mfe:foto_fija_avance_form_arbolada',outputFormat='application/json',count=1,propertyName=','.join(K),CQL_FILTER=f"INTERSECTS(geom,SRID=4326;POINT({r['lon']} {r['lat']}))")
    for k in range(3):
        try: f=json.loads(urllib.request.urlopen(B+urllib.parse.urlencode(p),timeout=25).read())['features']; return {k:f[0]['properties'].get(k) for k in K} if f else {}
        except Exception: time.sleep(1)
    return None
M=[m for m in json.load(open('meta.json')) if m['centro'] and (m['unc'] or 1e9)<=250]; g=np.random.default_rng(7); Z=[]
for m in M:
    for _ in range(6): q=g.uniform(1,25); a=g.uniform(0,6.283); Z.append(dict(lat=m['lat']+q*np.cos(a)/111.2,lon=m['lon']+q*np.sin(a)/84))
t0=time.time()
with ThreadPoolExecutor(8) as ex:
    for m,v in zip(M+Z,ex.map(one,M+Z)): m['mfe']=v
print('consultas',len(M)+len(Z),'fallos',sum(m['mfe'] is None for m in M+Z),round(time.time()-t0)); Z=[z for z in Z if z['mfe'] is not None]
json.dump(dict(M=M,Z=Z),open('sitios.json','w'))
C=[c for c in json.load(open(S+'bol2/donde.json'))['C'] if c.get('mfe')]; D=ts._dem()
for L in(M,C,Z):
    for r in L: r['x']=ts._topo(D,r['lat'],r['lon'])
RIB=('Fraxinus','Populus','Ulmus','Salix','Alnus','Betula'); s1=lambda r:str(r['mfe'].get('nom_sp1'))
rib=lambda r:float(any(k in s1(r)+' '+str(r['mfe'].get('nom_sp2')) for k in RIB)); sin=lambda r:float('Sin especie' in s1(r) or not r['mfe'])
def comp(L,K,f,mx=25):
    la=np.array([c['lat'] for c in K]); lo=np.array([c['lon'] for c in K]); o=[];w=[]
    for t in L:
        j=np.flatnonzero(np.hypot((la-t['lat'])*111.2,(lo-t['lon'])*84)<mx)
        if len(j)<5: continue
        a=f(t); b=np.array([f(K[k]) for k in j]); b=b[np.isfinite(b)]
        if np.isfinite(a) and len(b): o.append(np.mean((a>b)+.5*(a==b))); w.append((round(t['lat']*2),round(t['lon']*2)))
    o=np.array(o); u,iv=np.unique(np.array(w),axis=0,return_inverse=True); iv=iv.ravel(); S_,n=np.bincount(iv,o),np.bincount(iv); r=np.random.default_rng(1).integers(0,len(u),(2000,len(u))); e=np.percentile(S_[r].sum(1)/n[r].sum(1),[2.5,97.5]); return f'{o.mean():.2f} ({e[0]:.2f}-{e[1]:.2f}) n={len(o)}'
F={'árbol de ribera':rib,'fondo de valle':lambda r:-r['x'][4],'más bajo':lambda r:-r['x'][0],'sin árbol en el mapa':sin,'llano':lambda r:-r['x'][1]}
for n,f in F.items(): print(f'{n:22s} vs otras setas {comp(M,C,f)} | vs azar {comp(M,Z,f)}')
print('colmenillas',collections.Counter(s1(m) for m in M).most_common(10)); print('ribera colmenillas',np.mean([rib(m) for m in M]).round(2),'otras setas',np.mean([rib(c) for c in C]).round(2),'azar',np.mean([rib(z) for z in Z]).round(2)); print('sin árbol',np.mean([sin(m) for m in M]).round(2),np.mean([sin(c) for c in C]).round(2),np.mean([sin(z) for z in Z]).round(2)); print('altitud',np.percentile([m['x'][0] for m in M],[10,50,90]).round())
import yaml; zs=yaml.safe_load(open(RP+'config/madrid_zones.yaml'))['zones']; A=[m for m in json.load(open('meta.json')) if m['centro']]
it=zs.items() if isinstance(zs,dict) else [(z.get('id') or z.get('zone_id'),z) for z in zs]
print({k:sum(v['bbox_wgs84']['min_lat']<=m['lat']<=v['bbox_wgs84']['max_lat'] and v['bbox_wgs84']['min_lon']<=m['lon']<=v['bbox_wgs84']['max_lon'] for m in A) for k,v in it},'de',len(A))

# ¿Distingue el detector actual una cita real de una movida o de un «no encontré» falso?
import sys,json; import rutas; import numpy as np
from boletus_madrid.model.engine import MultiZoneEngine; from boletus_madrid.dev.platform import build_pin_audit; from boletus_madrid.geo.crs import wgs84_to_utm30n,utm30n_to_wgs84
eng=MultiZoneEngine(); g=np.random.default_rng(2); D=str(rutas.RAIZ/'data')+'/'; R=[]; seen=set()
for r in json.load(open(D+'validation/gbif_boletus_madrid_all.json')): R.append((r['species_key'],r['lon'],r['lat'],r['eventDate'][:10],r.get('uncertainty_m')))
for r in json.load(open(D+'raw/external_gbif_centro.json')): R.append((r['sp'],r['lon'],r['lat'],r['iso'],r['unc']))
P=[]
for s,lo,la,d,u in R:
    k=(s,round(lo,3),round(la,3),d)
    if k in seen or u is None or u>250: continue
    seen.add(k); z=eng.resolve_zone(lo,la) if hasattr(eng,'resolve_zone') else None
    for zid,e in eng.engines.items():
        x,y=wgs84_to_utm30n(lo,la); a,b=e.grid.xy_to_rowcol(float(x),float(y)); a,b=int(round(float(a))),int(round(float(b)))
        if 0<=a<e.grid.height and 0<=b<e.grid.width: P.append((s,lo,la,d,zid,a,b)); break
def mueve(p):
    s,lo,la,d,zid,a,b=p; e=eng.engines[zid]; h=e.static['host_id']; m=e.grid.resolution_m
    for _ in range(4000):
        q=g.uniform(1000,5000)/m; t=g.uniform(0,2*np.pi); i,j=int(a+q*np.sin(t)),int(b+q*np.cos(t))
        if 0<=i<e.grid.height and 0<=j<e.grid.width and h[i,j]>.5: x,y=e.grid.rowcol_to_xy(i,j); lo2,la2=utm30n_to_wgs84(np.array([x]),np.array([y])); return s,float(lo2[0]),float(la2[0]),d
    return None
class St:
    def __init__(s,l): s.l=l
    def list_findings(s): return s.l
class Dv:
    def get_pin_decisions(s): return {}
def audita(L,found=True): 
    out=[]
    for i,(s,lo,la,d) in enumerate(L): out+=build_pin_audit(eng,St([dict(id=i,lon=lo,lat=la,species=s,date=d,found=found,notes='')]),Dv())['items']  # de uno en uno: sin efecto ráfaga
    return out
V=[p[:4] for p in P]; Mv=[m for m in map(mueve,P) if m]; res={}
from collections import Counter
A=audita(V); B=audita(Mv); C=audita(V,False); auc=lambda n,p:float(np.mean([(a>np.array(n)).mean()+.5*(a==np.array(n)).mean() for a in p]))
pr=lambda I:[x['corruption_prob_pct'] for x in I]
for n,I in(('verdaderas',A),('movidas 1-5 km',B),('mismo sitio, dice que no encontró',C)): c=Counter(x['band'] for x in I); res[n]=dict(n=len(I),**{k:round(100*c[k]/len(I)) for k in('confiable','revision','cuarentena')},prob_mediana=float(np.median(pr(I)))); print(n,res[n])
res['auc_movida_vs_verdadera']=round(auc(pr(A),pr(B)),3); res['auc_falso_no_encontre']=round(auc(pr(A),pr(C)),3); print({k:v for k,v in res.items() if k[:3]=='auc'})
f=[(x['static_habitat_pct'],x['dynamic_fruiting_pct']) for x in A]; print('hábitat 0 en citas reales',np.mean([a<1 for a,_ in f]).round(2),'| momento: distintos valores según fecha?',np.percentile([b for _,b in f],[5,50,95])); json.dump(res,open('mentira.json','w'),indent=1,ensure_ascii=False)
# ¿usa el tiempo de esa fecha?
p=V[0]; print([build_pin_audit(eng,St([dict(id=1,lon=p[1],lat=p[2],species=p[0],date=d,found=True,notes='')]),Dv())['items'][0]['dynamic_fruiting_pct'] for d in('2017-10-15','2014-10-15','2023-10-15','2020-01-20','2020-07-20')])

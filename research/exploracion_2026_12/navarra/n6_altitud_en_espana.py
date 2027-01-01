"""La altitud según el clima, con las citas de toda España (condición 1 de NAVARRA.md). Usa las mismas tablas que citas_antiguas/a14: se ejecutó en el laboratorio y aquí solo se guarda.
Escribe data/validation/altitud_por_region.json."""
import sys
from com2 import *; import csv
from collections import defaultdict
ps=Per(False); R=json.load(open(S+'pz_modernas.json')); cells=sorted({gc(r['lat'],r['lon']) for r in R}); ci={c:i for i,c in enumerate(cells)}
ini,fin=(date(2016,1,1)-ps.D0).days,(date(2026,1,1)-ps.D0).days
ix=np.array(cells); E0=(ps.D0-date(1970,1,1)).days; T=np.full((len(cells),ps.N),np.nan,np.float32)
for f in glob.glob(f'{S}bol2/era/t_*.npy'):
    d=int(f.split('_')[-1][:-4])-E0; a=np.load(f)[0][ix[:,0],ix[:,1]]; n=a.shape[1]; p=max(0,-d); e=min(n,ps.N-d)
    if e>p: b=a[:,p:e]; ds=T[:,d+p:d+e]; ok=np.isfinite(b); ds[ok]=b[ok]
tm=np.nanmean(T[:,ini:fin],1); h=np.array([alt_celda(c) for c in cells]); nivel=tm+.0065*h
ref=np.mean([nivel[i] for c,i in ci.items() if abs(36+c[0]*.25-40.9)<.3 and abs(-10+c[1]*.25+3.9)<.3]); print('celdas',len(cells),'referencia Guadarrama',round(float(ref),2))
def reg(r):
    la,lo=r['lat'],r['lon']
    if r['centro']: return 'centro'
    if r['c']=='PT': return 'Portugal'
    if la>42.3 and lo<-.7: return 'norte húmedo'
    if la>41.9 and lo<.75: return 'Pirineo aragonés'
    if lo>.4 and la>40.5: return 'Cataluña'
    return 'resto'
G=defaultdict(list)
for r in R:
    i=ci[gc(r['lat'],r['lon'])]; dz=(ref-nivel[i])/.0065; p=PR[r['g']]['elevation_m']; t=lambda a: float(su.smooth_trapezoid(np.array([a]),p['min'],p['opt_low'],p['opt_high'],p['max'])[0])
    G[reg(r)].append((r['g'],r['alt_m'],dz,t(r['alt_m']),t(r['alt_m']+dz)))
J={}
for k,v in G.items():
    a=np.array([x[1:] for x in v],float); ok=np.isfinite(a).all(1); a=a[ok]; print(f"{k:18} citas {len(a):5} altitud mediana {np.median(a[:,0]):5.0f}  metros que se suman {np.median(a[:,1]):5.0f} (de {np.percentile(a[:,1],10):.0f} a {np.percentile(a[:,1],90):.0f})  cero por altitud: antes {100*np.mean(a[:,2]<=.01):3.0f} %  ahora {100*np.mean(a[:,3]<=.01):3.0f} %   nota media de altitud {a[:,2].mean():.2f} -> {a[:,3].mean():.2f}")
    for s in('edulis','pinophilus','aereus','reticulatus'):
        b=np.array([x[1:] for x in v if x[0]==s],float); b=b[np.isfinite(b).all(1)]
        if len(b)>=15: print(f"     {s:12}{len(b):5}  mediana {np.median(b[:,0]):5.0f} m -> {np.median(b[:,0]+b[:,1]):5.0f} m   cero {100*np.mean(b[:,2]<=.01):3.0f} -> {100*np.mean(b[:,3]<=.01):3.0f} %")
    u=lambda b:dict(citas=len(b),altitud_mediana=round(float(np.median(b[:,0]))),equivalente_mediana=round(float(np.median(b[:,0]+b[:,1]))),cero_antes_pct=round(100*float(np.mean(b[:,2]<=.01))),cero_ahora_pct=round(100*float(np.mean(b[:,3]<=.01))))
    J[k]=dict(metros_que_se_suman=round(float(np.median(a[:,1]))),todos=u(a),por_seta={s:u(b) for s in('edulis','pinophilus','aereus','reticulatus') for b in[np.array([x[1:] for x in v if x[0]==s],float).reshape(-1,4)] for b in[b[np.isfinite(b).all(1)]] if len(b)>=15})
json.dump(dict(_que_es="Citas de boletus de 2010 a 2026: a cuántas da un cero la regla de altitud, tal cual y sumando los metros que dice el clima (docs/knowledge/expansion/NAVARRA.md, apartado 3)",regiones=J),open(sys.argv[1] if len(sys.argv)>1 else RP+'data/validation/altitud_por_region.json','w'),ensure_ascii=False,indent=1)

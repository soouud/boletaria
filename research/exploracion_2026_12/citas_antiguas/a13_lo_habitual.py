"""Lo habitual de cada mes con y sin mezcla, y los saltos de un día a otro."""
from lee import RP; import sys,numpy as np,tempfile; sys.path.insert(0,RP+'src'); from pathlib import Path
from boletus_madrid.weather import store; store.DEFAULT_WEATHER_DB=Path(tempfile.mkdtemp())/'w.db'
from boletus_madrid.model.engine import MultiZoneEngine; from boletus_madrid.model import when_blend as wb
M=MultiZoneEngine()
for z,sp in(('guadarrama_lozoya','pinophilus'),('soria_urbion','aereus'),('soria_urbion','edulis')):
    e=M.engines[z]; on={};of={}
    for m in range(1,13):
        for f,o in((True,on),(False,of)): e.profiles[sp]['when_blend']=f; e._hist_multiyear_cache.clear(); o.update({k:v['10y']['pct'] for k,v in e.compute_historical_multi_year_bands(sp,2027,m)['by_date'].items()})
    k=list(on); a=np.array([on[x] for x in k]); b=np.array([of[x] for x in k]); i=np.argsort(-np.abs(np.diff(a)))[:5]; print(z,sp,[(k[j+1],round(a[j]),round(a[j+1]),'antes',round(b[j]),round(b[j+1])) for j in i])
    mes=np.array([int(x[5:7]) for x in k]); print('   media de cada mes: antes',[round(b[mes==m].mean()) for m in range(1,13)],'ahora',[round(a[mes==m].mean()) for m in range(1,13)])
    print('   saltos >8 puntos: ahora',int((np.abs(np.diff(a))>8).sum()),'antes',int((np.abs(np.diff(b))>8).sum()),'| salto medio ahora',np.abs(np.diff(a)).mean().round(2),'antes',np.abs(np.diff(b)).mean().round(2))


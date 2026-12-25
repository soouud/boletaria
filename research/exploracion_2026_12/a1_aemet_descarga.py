# Tiempo diario de TODAS las estaciones de AEMET, 2009-2026. Unos 10 minutos.
# La clave se lee de la variable AEMET_API_KEY: no la escribas nunca en un fichero del repositorio.
import rutas
import gzip,json,os,time,requests
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor
K=os.environ.get('AEMET_API_KEY') or exit('Falta AEMET_API_KEY'); B='https://opendata.aemet.es/opendata/api'; S=requests.Session(); os.makedirs('aemet/dias',exist_ok=True)
def get(p,n=8):
    for k in range(n):
        try:
            r=S.get(B+p,headers={'api_key':K},timeout=60)
            if r.status_code==429: time.sleep(20); continue
            j=r.json(); e=j.get('estado')
            if e==429: time.sleep(20); continue
            if e==404: return []
            if e!=200: raise RuntimeError(f"{e} {j.get('descripcion')}")
            q=S.get(j['datos'],timeout=120)
            if q.status_code==429: time.sleep(20); continue
            q.encoding='latin-1'; d=json.loads(q.text)
            if isinstance(d,dict): 
                if d.get('estado')==404: return []
                raise RuntimeError(str(d)[:100])
            return d
        except Exception as x: err=x; time.sleep(5+5*k)
    raise err
json.dump(get('/valores/climatologicos/inventarioestaciones/todasestaciones'),open('aemet/inventario.json','w'))
T=[]; d=date(2009,6,1)
while d<date(2026,12,20): e=min(d+timedelta(days=14),date(2026,12,20)); T.append((d,e)); d=e+timedelta(days=1)
def f(t):
    s,e=t; o=f'aemet/dias/{s}.json.gz'
    if os.path.exists(o): return 0
    try: r=get(f'/valores/climatologicos/diarios/datos/fechaini/{s}T00:00:00UTC/fechafin/{e}T23:59:59UTC/todasestaciones')
    except Exception as x: print('falta',s,str(x)[:100],flush=True); return 0
    r=[{k:x.get(k) for k in('fecha','indicativo','tmed','prec','tmin','tmax','velmedia','hrMedia','sol')} for x in r]
    with gzip.open(o+'.t','wt') as h: json.dump(r,h)
    os.replace(o+'.t',o); return len(r)
t=time.time(); n=0; print(len(T),'tramos',flush=True)
with ThreadPoolExecutor(3) as ex:
    for i,k in enumerate(ex.map(f,T)):
        n+=k
        if i%20==0: print(i,n,round(time.time()-t),flush=True)
print('hecho',n,round(time.time()-t))

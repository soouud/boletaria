from rutas_heladas import RP, AEMET
from h1_previsiones_archivadas import *; import re
m=requests.get(B+'data_run/dwd_icon_eu/2026/11/10/0000Z/meta.json').json(); w=m['crs_wkt']; bb=[float(x) for x in re.search(r'BBOX\[([^\]]*)',w).group(1).split(',')]; print(bb,len(m['valid_times']),m['valid_times'][:3],m['valid_times'][-1])
r=OmFileReader.from_fsspec(F,'data_run/dwd_icon_eu/2026/11/10/0000Z/temperature_2m.om'); print(r.shape); res=.0625; I=[(int(round((a-bb[0])/res)),int(round((b-bb[1])/res))) for a,b in P]
h=np.asarray(OmFileReader.from_fsspec(F,'data/dwd_icon_eu/static/HSURF.om').read_array((slice(0,r.shape[0]),slice(0,r.shape[1])))); HH=np.array([h[i] for i in I]); print('altitud modelo',HH.round())
def g(d):
    try: q=OmFileReader.from_fsspec(F,f'data_run/dwd_icon_eu/{d:%Y/%m/%d}/0000Z/temperature_2m.om'); return d,np.stack([np.asarray(q.read_array((slice(i,i+1),slice(j,j+1),slice(0,q.shape[2])))).ravel() for i,j in I])
    except Exception as e: return d,str(e)[:60]
D=[date(2026,9,28)+timedelta(days=i) for i in range(82)]; t=time.time()
with ThreadPoolExecutor(12) as ex: O=dict(ex.map(g,D))
ok={str(d):a for d,a in O.items() if not isinstance(a,str)}; print(len(ok),[a for a in O.values() if isinstance(a,str)][:2],round(time.time()-t)); np.savez('icon.npz',HH=HH,**ok)

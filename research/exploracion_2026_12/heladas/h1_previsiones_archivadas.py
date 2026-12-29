from rutas_heladas import RP, AEMET
import sys
import numpy as np,json,requests,time; import run_honest_validation as hv; from omfiles import OmFileReader; from datetime import date,timedelta; from concurrent.futures import ThreadPoolExecutor,as_completed
from boletus_madrid.config import load_zones_config
Z=load_zones_config(); P=[(0.5*(z.bbox_wgs84.min_lat+z.bbox_wgs84.max_lat),0.5*(z.bbox_wgs84.min_lon+z.bbox_wgs84.max_lon)) for z in Z.values()]; IX=[(int(round((a+90)/.25)),int(round((b+180)/.25))) for a,b in P]
y0,y1=min(i for i,_ in IX),max(i for i,_ in IX)+1; x0,x1=min(j for _,j in IX),max(j for _,j in IX)+1; F=hv._S3Range(); B='https://openmeteo.s3.amazonaws.com/'
def lee(p):
    r=OmFileReader.from_fsspec(F,p); a=np.asarray(r.read_array((slice(y0,y1),slice(x0,x1),*[slice(0,n) for n in r.shape[2:]])),np.float32); return np.stack([a[i-y0,j-x0] for i,j in IX]),r.shape
def job(j):
    m,d,v=j; q=f'data_run/{m}/{d:%Y/%m/%d}/0000Z/'
    for k in range(3):
        try: return j,lee(q+v+'.om')[0]
        except Exception as e: err=e; time.sleep(.5)
    return j,str(err)[:80]
if __name__=='__main__':
    t=time.time(); 
    if len(sys.argv)>1:
        a,s=lee('data_run/ecmwf_ifs025/2026/11/10/0000Z/temperature_2m.om'); print(s,a.shape,a[0][:8],round(time.time()-t,1)); m=requests.get(B+'data_run/ecmwf_ifs025/2026/11/10/0000Z/meta.json').json(); print(len(m['valid_times']),m['valid_times'][-1]); m=requests.get(B+'data_run/ecmwf_aifs025_single/2026/11/10/0000Z/meta.json').json(); print(len(m['valid_times']),m['valid_times'][:3],m['valid_times'][-1])
        for mo in('ecmwf_ifs025','ecmwf_aifs025_single'):
            try: print(mo,np.asarray(OmFileReader.from_fsspec(F,f'data/{mo}/static/HSURF.om').read_array((slice(y0,y1),slice(x0,x1)))).shape)
            except Exception as e: print(mo,str(e)[:90])
        sys.exit()
    D=[date(2026,9,27)+timedelta(days=i) for i in range((date(2026,12,14)-date(2026,9,27)).days+1)]; J=[(m,d,v) for m in('ecmwf_ifs025','ecmwf_aifs025_single') for d in D for v in('temperature_2m','precipitation')]; O={}; bad=0
    with ThreadPoolExecutor(16) as ex:
        for f in as_completed([ex.submit(job,j) for j in J]):
            j,a=f.result()
            if isinstance(a,str): bad+=1; continue
            O[f'{j[0]}|{j[1]}|{j[2]}']=a
    np.savez('runs.npz',**O); print(len(O),'mal',bad,round(time.time()-t))

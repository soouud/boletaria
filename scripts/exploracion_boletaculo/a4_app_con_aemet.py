# El modelo de la app y la lluvia sola, con ERA5 y con estaciones, ante las mismas citas y los mismos días
import rutas
from base import *; from exp import boot,M as META; import run_external_validation as ev, time
from boletus_madrid.config import load_species_profiles; from boletus_madrid.weather.open_meteo import DailyWeatherSeries
from boletus_madrid.weather.downscale import downscale_microclimate; from boletus_madrid.model.suitability import compute_dynamic_fruiting; from boletus_madrid.model.engine import _doy_to_solar_key
from concurrent.futures import ProcessPoolExecutor
z=np.load('puntos.npz'); Q={k:z[k] for k in z.files}; row={int(s):i for i,s in enumerate(Q['sid'])}; prof=load_species_profiles(); terr=ev.neutral_terrain(prof); iso=[d.isoformat() for d in dates]
ET={f:np.stack([hv._hargreaves(Q[f+'_T'][i],Q[f+'_TN'][i],Q[f+'_TX'][i],Q['lat'][i],doy) for i in range(len(Q['lat']))]) for f in('era','am')}
from boletus_madrid.weather.aemet import SOIL_MOISTURE_DAILY_MEMORY as ME,SOIL_MOISTURE_PER_MM as PM
gap=np.nan_to_num(Q['am_P']-Q['era_P']); dl=np.zeros_like(gap); c=np.zeros(len(gap))
for i in range(gap.shape[1]): c=ME*c+PM*gap[:,i]; dl[:,i]=c
SMf={'era':Q['SM'],'am':np.clip(Q['SM']+dl,.06,.50)}
def uno(a):
    sp,p,idx=a; o=[]
    for f in('era','am'):
        for i in idx:
            s=slice(i-28,i+1); 
            w=DailyWeatherSeries(dates=iso[s],precip_mm=Q[f+'_P'][p,s].astype(float),temp_2m_c=Q[f+'_T'][p,s].astype(float),soil_temp_c=(Q['ST'][p,s]+.6*(Q[f+'_T'][p,s]-Q['era_T'][p,s])).astype(float),soil_moisture=SMf[f][p,s].astype(float),wind_kmh=np.full(29,8.),et0_mm=ET[f][p,s].astype(float),ref_elevation_m=0.,source=f,temp_min_c=Q[f+'_TN'][p,s].astype(float))
            k=_doy_to_solar_key(iso[i])[1]; m=downscale_microclimate(terr,w,solar_key=k,solar_stats=(float(terr[k][0]),1.)); o.append(float(compute_dynamic_fruiting(np.ones(1),m,prof[sp])['dynamic_fruiting'][0]))
    o=np.array(o).reshape(2,-1); l=[[Q[f+'_P'][p,i-n+1:i+1].sum() for i in idx] for f in('era','am') for n in(29,45)]; g=lambda v:float(np.mean((v[0]>np.array(v[1:]))+.5*(v[0]==np.array(v[1:])))); return [g(v) for v in o]+[g(v) for v in l]
if __name__=='__main__':
    t=time.time(); T=np.load('tabla_am.npz'); st,tp,y,I=T['st'],T['tp'],T['y'],T['i']; b=np.r_[np.where(y==1)[0],len(y)]; J=[(META[st[a]]['g'].split()[1],row[int(st[a])],I[a:c]) for a,c in zip(b[:-1],b[1:])]; key=[(int(st[a]),str(tp[a])) for a in b[:-1]]; print(len(J),sum(len(j[2]) for j in J),flush=True)
    with ProcessPoolExecutor(4) as ex: R=np.array(list(ex.map(uno,J,chunksize=20)))
    NM=['app ERA5','app estaciones','lluvia29 ERA5','lluvia45 ERA5','lluvia29 estaciones','lluvia45 estaciones']; np.savez('app_am.npz',R=R,st=np.array([k[0] for k in key]),tp=np.array([k[1] for k in key]))
    yy=np.array([META[k[0]]['y'] for k in key]); ce=np.array([META[k[0]]['centro'] for k in key]); tt=np.array([k[1] for k in key])
    for tipo in('Dp','Ds','A'):
        print('\n',tipo)
        for a,c in((0,1),(2,4),(3,5)):
            for nm,m in(('resto',~ce&(tt==tipo)),('centro',ce&(tt==tipo))): u,v,d=boot(R[m,a],yy[m]),boot(R[m,c],yy[m]),boot(R[m,c],yy[m],R[m,a]); print(f'  {NM[a]:14s} {nm:7s} {u[0]:.3f} -> con estaciones {v[0]:.3f} [{v[1]:.3f}-{v[2]:.3f}]  dif {d[0]:+.3f} [{d[1]:+.3f},{d[2]:+.3f}] n={m.sum()}')
    print(round(time.time()-t),'s')

# Notas del modelo y de los rivales, ANTES de leer las cosechas
import rutas,sys
from base import *; import freeze_shadow_model as f, run_external_validation as ev; from boletus_madrid.model import shadow as sh; from boletus_madrid.config import load_zones_config,load_species_profiles
from boletus_madrid.weather.open_meteo import DailyWeatherSeries as DW,SOIL_MOISTURE_DAILY_MEMORY as ME,SOIL_MOISTURE_PER_MM as PM; from boletus_madrid.weather.downscale import downscale_microclimate; from boletus_madrid.model.suitability import compute_dynamic_fruiting; from boletus_madrid.model.engine import _doy_to_solar_key
Z=load_zones_config(); m=sh.load_model(); prof=load_species_profiles()['edulis']; terr=ev.neutral_terrain(load_species_profiles()); ZN=['soria_pinar_grande','soria_urbion']; iz=[list(m['zones']).index(z) for z in ZN]; cal=m['calendar'][0]
def app(ds,P_,T_,TN_,ST_,SM_,ET_,js):
    o=[]
    for j in js:
        w=slice(j-28,j+1); s=DW(dates=ds[w],precip_mm=P_[w],temp_2m_c=T_[w],soil_temp_c=ST_[w],soil_moisture=SM_[w],wind_kmh=np.full(29,8.),et0_mm=ET_[w],ref_elevation_m=0.,source='x',temp_min_c=TN_[w]); k=_doy_to_solar_key(ds[j])[1]; q=downscale_microclimate(terr,s,solar_key=k,solar_stats=(float(terr[k][0]),1.)); o.append(float(compute_dynamic_fruiting(np.ones(1),q,prof)['dynamic_fruiting'][0]))
    return np.array(o)
D=dem(); out={'semana':{},'anio':{}}
CE=[((Z[z].bbox_wgs84.min_lat+Z[z].bbox_wgs84.max_lat)/2,(Z[z].bbox_wgs84.min_lon+Z[z].bbox_wgs84.max_lon)/2) for z in ZN]; cells=[gc(*c) for c in CE]; elc=[np.nanmean([topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) for c in cells]
S=np.load('soria94_24.npz'); d9=[(date(1994,1,1)+timedelta(days=i)).isoformat() for i in range(S['p'].shape[1])]; dy=sh.day_of_year(d9); yy=np.array([int(d[:4]) for d in d9]); ref=(yy>=1995)&(yy<=2022)
J=np.array([i for i,d in enumerate(d9) if 1995<=yy[i]<=2024 and '09-01'<=d[5:]<='12-20']); F=[]
for n in(0,1):
    h=m['zone_elev_m'][iz[n]]; dz=-.0065*(h-elc[n]); p,t,tn,tx=S['p'][n].astype(float),S['t'][n]+dz,S['tn'][n]+dz,S['tx'][n]+dz; sig=sh.compute_signals(p,t,tn); nor=sh.normals({k:v[ref] for k,v in sig.items()},dy[ref])
    a=sh.raw_score(m,sh.build_features(sig,nor,cal,J,dy)); b=app(d9,p,t,tn,S['st'][n]+dz,S['sm'][n].astype(float),hv._hargreaves(t,tn,tx,CE[n][0],dy),J); r=sh._rolling_sum(p,75)[J]; F.append([a,b,np.sqrt(r/r[np.isin(J,np.where(ref)[0])].mean()),cal[dy[J]-1],sh._rolling_sum(p,45)[J]])
np.savez('v2_dias.npz',x=np.mean(F,0).T,y=yy[J],s=np.array([date.fromisoformat(d9[i]).isocalendar()[1] for i in J]),p=np.array([S['p'][:,(yy==y)&np.array(['08-15'<=d[5:]<='10-31' for d in d9])].sum(1).mean() for y in range(1995,2025)])); print('listo',len(J))

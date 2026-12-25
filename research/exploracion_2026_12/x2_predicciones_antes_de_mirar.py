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
# --- semanas, con las estaciones de la app
M=np.load('aemet/mat.npz'); M={k:M[k] for k in M.files}; f.LAST=date(2026,12,10); ds=[(f.FIRST+timedelta(days=i)).isoformat() for i in range((f.LAST-f.FIRST).days+1)]; dy=sh.day_of_year(ds); off=di(ds[0]); R={k:[] for k in('modelo','calendario','app','lluvia45')}
CE=[((Z[z].bbox_wgs84.min_lat+Z[z].bbox_wgs84.max_lat)/2,(Z[z].bbox_wgs84.min_lon+Z[z].bbox_wgs84.max_lon)/2) for z in ZN]; cells=[gc(*c) for c in CE]; W=carga(cells); elc=[np.nanmean([topo(D,36+c[0]*.25+a,-10+c[1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]) for c in cells]; J=[i for i,d in enumerate(ds) if d[:4] in('2019','2020','2021','2022','2023','2024') and '08-25'<=d[5:]<='12-20']
for n,z in enumerate(ZN):
    w=f.zone_history(Z[z],M); h=m['zone_elev_m'][iz[n]]; ref=float(Z[z].ref_station['elev_m']); x=w.copy(); x[1:]+=sh.LAPSE_C_PER_M*(h-ref); nor={k:m[f'normal_{k}'][iz[n]] for k in(f'{r}_{s}' for r in sh._RARE for s in('mean','std'))}
    R['modelo'].append(sh.raw_score(m,sh.build_features(sh.compute_signals(*x),nor,cal,np.array(J),dy))); R['calendario'].append(cal[dy[J]-1]); R['lluvia45'].append(np.array([w[0][j-44:j+1].sum() for j in J]))
    L=w.shape[1]; E={k:W[k][n][off:off+L].astype(float) for k in W}; g=np.nan_to_num(w[0]-E['P']); dl=np.zeros(L); c=0.
    for j in range(L): c=ME*c+PM*g[j]; dl[j]=c
    dz=-.0065*(h-elc[n]); R['app'].append(app(ds,w[0],x[1],x[2],E['ST']+dz+.6*(x[1]-E['T']-dz),np.clip(E['S1']+dl,.06,.5),hv._hargreaves(x[1],x[2],x[1]+(x[1]-x[2]),CE[n][0],dy),J))
for i,j in enumerate(J):
    y,s,_=date.fromisoformat(ds[j]).isocalendar(); out['semana'].setdefault(f'{y}-{s:02d}',[]).append([float(np.mean([R[k][n][i] for n in(0,1)])) for k in R])
out['semana']={k:dict(zip(R,np.mean(v,0).round(5).tolist())) for k,v in out['semana'].items() if len(v)==7}
# --- años, con ERA5
S=np.load('soria94.npz'); d9=[(date(1994,1,1)+timedelta(days=i)).isoformat() for i in range(S['p'].shape[1])]; dy=sh.day_of_year(d9); yy=np.array([int(d[:4]) for d in d9]); T={k:[] for k in R}
for n in(0,1):
    h=m['zone_elev_m'][iz[n]]; dz=-.0065*(h-elc[n]); p,t,tn,tx=S['p'][n].astype(float),S['t'][n]+dz,S['tn'][n]+dz,S['tx'][n]+dz; sig=sh.compute_signals(p,t,tn); nor=sh.normals({k:v[yy>=1995] for k,v in sig.items()},dy[yy>=1995]); a=[];b=[];r=[];l=[]
    for y in range(1995,2023):
        J=np.array([i for i in range(len(d9)) if yy[i]==y and '09-15'<=d9[i][5:]<='11-30']); a.append(sh.raw_score(m,sh.build_features(sig,nor,cal,J,dy)).mean()); b.append(app(d9,p,t,tn,S['st'][n]+dz,S['sm'][n].astype(float),hv._hargreaves(t,tn,tx,CE[n][0],dy),J[::3]).mean()); r.append(p[[i for i in range(len(d9)) if yy[i]==y and '08-15'<=d9[i][5:]<='10-31']].sum()); l.append(0)
    T['modelo'].append(a); T['app'].append(b); T['lluvia45'].append(r)
out['anio']={str(1995+i):dict(modelo=float(np.mean([x[i] for x in T['modelo']])),app=float(np.mean([x[i] for x in T['app']])),lluvia=float(np.mean([x[i] for x in T['lluvia45']]))) for i in range(28)}
json.dump(out,open('predicciones_examen.json','w'),indent=1); print(len(out['semana']),len(out['anio']))

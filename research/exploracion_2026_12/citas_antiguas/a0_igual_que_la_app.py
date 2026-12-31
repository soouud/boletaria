from com2 import *; import tempfile
from boletus_madrid.weather.open_meteo import DailyWeatherSeries as DW; from boletus_madrid.weather.downscale import downscale_microclimate as dm
B=np.load(S+'nc/tabla.npz')['B'].astype(float); B=B[np.isfinite(B).all(1)]; g=np.random.default_rng(0)
for sp in SP[:4]:
    T={k:np.array([v]) for k,v in dict(dem=0.,twi=6.8,fcc_pct=FC[sp],wind_exposure=.4,soil_sand_pct=60.,solar_mid_autumn=0.).items()}; D=[]
    for i in g.integers(0,len(B),300):
        b=B[i]; soil=np.full(46,b[46]); soil[-1]=b[47]; soil[-5:-1]=(5*b[46]-b[47])/4; doy=int(g.integers(1,366)); s=DW(dates=['2020-01-01']*46,precip_mm=b[:46][::-1],temp_2m_c=soil,soil_temp_c=soil,soil_moisture=np.full(46,b[48]),wind_kmh=np.full(46,8.),et0_mm=np.full(46,b[49]),ref_elevation_m=0.,source='x')
        r=float(su.compute_dynamic_fruiting(np.ones(1),dm(T,s,solar_stats=(0.,1.),profile=PR[sp]),PR[sp],doy=doy)['dynamic_fruiting'][0]); D.append((r,app_bol(b[None,:50],np.array([doy]),sp)[0]))
    D=np.array(D); print(sp,'dif máx',np.abs(D[:,0]-D[:,1]).max().round(4),'corr',np.corrcoef(D.T)[0,1].round(4))

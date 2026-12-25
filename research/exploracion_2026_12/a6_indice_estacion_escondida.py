# Índice de la app en 59 sitios de montaña con estación ESCONDIDA: ¿quién se acerca más al índice con su tiempo real?
import rutas
from am import *; import run_external_validation as ev, time; from concurrent.futures import ProcessPoolExecutor
from boletus_madrid.config import load_species_profiles; from boletus_madrid.weather.open_meteo import DailyWeatherSeries,SOIL_MOISTURE_DAILY_MEMORY as ME,SOIL_MOISTURE_PER_MM as PM
from boletus_madrid.weather.downscale import downscale_microclimate; from boletus_madrid.model.suitability import compute_dynamic_fruiting; from boletus_madrid.model.engine import _doy_to_solar_key
M=monta(); L=[r['i'] for r in json.load(open('loso.json')) if r['cen'] and r['alt']>=900]; prof=load_species_profiles(); terr=ev.neutral_terrain(prof); iso=[d.isoformat() for d in dates]
cc=[gc(M['lat'][i],M['lon'][i]) for i in L]; cells=sorted(set(cc)); W=carga(cells); D=dem()
def uno(n):
    i=L[n]; c=cells.index(cc[n]); e=np.nanmean([topo(D,36+cells[c][0]*.25+a,-10+cells[c][1]*.25+b)[0] for a in(-.1,0,.1) for b in(-.1,0,.1)]); dz=-.0065*(M['alt'][i]-e)
    E=dict(P=W['P'][c],T=W['T'][c]+dz,TN=W['TN'][c]+dz,TX=W['TX'][c]+dz); v=rellena(M,M['lat'][i],M['lon'][i],M['alt'][i],quita=i); K=dict(P='prec',T='tmed',TN='tmin',TX='tmax')
    lleno=lambda a,b:np.where(np.isfinite(a),a,b); S={'era':E,'vecinas':{k:lleno(v[q],E[k]) for k,q in K.items()},'real':{k:lleno(M[q][i],E[k]) for k,q in K.items()}}; ok=np.isfinite(M['prec'][i])&np.isfinite(M['tmed'][i]); out=[]
    for f,s in S.items():
        g=np.nan_to_num(s['P']-E['P']); d=np.zeros(N); x=0.
        for j in range(N): x=ME*x+PM*g[j]; d[j]=x
        s['SM']=np.clip(W['S1'][c]+d,.06,.5); s['ST']=W['ST'][c]+dz+.6*(s['T']-E['T']); s['ET']=hv._hargreaves(s['T'],s['TN'],s['TX'],M['lat'][i],doy)
    for y in range(2010,2027):
        for j in range(di(f'{y}-09-15'),di(f'{y}-11-30'),4):
            w=slice(j-28,j+1)
            if ok[w].mean()<.95: continue
            r=[]
            for f,s in S.items():
                q=lambda k:s[k][w].astype(float); ser=DailyWeatherSeries(dates=iso[w],precip_mm=q('P'),temp_2m_c=q('T'),soil_temp_c=q('ST'),soil_moisture=q('SM'),wind_kmh=np.full(29,8.),et0_mm=q('ET'),ref_elevation_m=0.,source=f,temp_min_c=q('TN')); k=_doy_to_solar_key(iso[j])[1]; m=downscale_microclimate(terr,ser,solar_key=k,solar_stats=(float(terr[k][0]),1.)); r.append(float(compute_dynamic_fruiting(np.ones(1),m,prof['edulis'])['dynamic_fruiting'][0]))
            out.append([i,y]+r)
    return out
if __name__=='__main__':
    t=time.time()
    with ProcessPoolExecutor(4) as ex: R=np.array([r for a in ex.map(uno,range(len(L))) for r in a])
    e,v=np.abs(R[:,2]-R[:,4])*100,np.abs(R[:,3]-R[:,4])*100; print('casos',len(R),'estaciones',len(set(R[:,0])),f'| índice medio {R[:,4].mean()*100:.0f} | error con ERA5 {e.mean():.1f} puntos, con vecinas {v.mean():.1f} ({(v.mean()/e.mean()-1)*100:+.0f} %)')
    u=np.unique(R[:,0]); r=np.random.default_rng(1); S=np.array([[e[R[:,0]==k].sum(),v[R[:,0]==k].sum()] for k in u]); b=S[r.integers(0,len(u),(3000,len(u)))].sum(1); print('margen',np.percentile((b[:,1]/b[:,0]-1)*100,[2.5,97.5]).round(0),'mejor en',np.mean(S[:,1]<S[:,0]).round(2),'de las estaciones')
    f=lambda a,b:2*((a>=.65)&(b>=.65)).sum()/((a>=.65).sum()+(b>=.65).sum()); print('días buenos (>=65 %) reales',int((R[:,4]>=.65).sum()),'detecta ERA5',round(((R[:,2]>=.65)&(R[:,4]>=.65)).sum()/(R[:,4]>=.65).sum(),2),'vecinas',round(((R[:,3]>=.65)&(R[:,4]>=.65)).sum()/(R[:,4]>=.65).sum(),2),'F1',round(f(R[:,2],R[:,4]),2),round(f(R[:,3],R[:,4]),2)); print(round(time.time()-t),'s')

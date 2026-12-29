from n4_ajuste_y_examen import *
fi=json.load(open('final4.json')); c=np.array(fi['c']); To=c[2]/(-2*c[3]); print('temperatura mejor',10+5*To,'anchura',5/np.sqrt(-2*c[3])); RU={}
for sp in INI:
    q=fi['Q'][sp]; pk=[[round(q[0]),round(abs(q[1])+5),round(abs(q[2])+5),1.]]+([[round(q[3]),round(abs(q[4])+5),round(abs(q[5])+5),round(float(np.exp(q[6])),2)]] if len(q)>3 else []); full=((fi['top'][sp]-c[0]*np.log(1.01)+c[3]*To**2)/c[1])**2  # techo sin el valor de la temperatura ideal
    full=((fi['top'][sp]-c[0]*np.log(1.01)-(-c[3]*To**2))/c[1])**2; RU[sp]=dict(season_peaks=pk,season_power=round(c[0],2),rain_days=45 if sp=='niscalo' else 29,rain_full_mm=round(full),rain_weight=round(c[1],3),temp_best_c=round(10+5*To,1),temp_spread_c=round(5/np.sqrt(-2*c[3]),1),floor=.1,rain_min_mm=10)
print(json.dumps(RU,indent=0)); from boletus_madrid.model.suitability import _fitted_fruiting,season_curve
def app2(sp,fl=None):
    ru=dict(RU[sp]); ru['floor']=ru['floor'] if fl is None else fl; se=np.array([season_curve(k,ru['season_peaks']) for k in range(367)]); o=np.zeros(len(d)); 
    for k in range(1,367): m=(d==k)&(g[st]==sp); o[m]=_fitted_fruiting(np.ones(m.sum()),dict(rule_rain_mm=LL[m]**2,rule_temp_c=r('temp20')[m]),dict(fruiting_rule=ru),k)['dynamic_fruiting']
    return o
for sp in INI:
    V={'app':dyn(B,d,PR[sp],sp),'regla cód.':app2(sp),'sin suelo':app2(sp,0.)}; tabla(V,sp,{'centro':cen,'España':es},[('regla cód.','app')])
    for n,x in V.items(): print('  ',n,'días de cita',np.percentile(x[y&(tp=='A')&(g[st]==sp)&es[st]]*100,[10,25,50,75,90]).round(),'otros años',np.percentile(x[~y&(tp=='A')&(g[st]==sp)&es[st]]*100,[10,25,50,75,90]).round())

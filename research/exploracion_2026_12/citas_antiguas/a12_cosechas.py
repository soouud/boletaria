"""La mezcla frente a las cosechas de edulis de Cesefor. Sus cifras no están en el repositorio (ver x3_examen.py)."""
from a11_mezcla import *; from scipy.stats import spearmanr; from datetime import date,timedelta; from boletus_madrid.model.suitability import compute_season_gate as g
B=RP+'data/raw/exploracion/bol2/'; z=np.load(B+'v2_dias.npz'); X,Y,W=z['x'],z['y'],z['s']; C=json.load(open(B+'cosechas_cesefor.json')); An={int(k):v for k,v in C['anios'].items()}; Se={int(y):{int(k):v for k,v in d.items()} for y,d in C['semanas'].items()}
D=[date(y,9,1)+timedelta(days=i) for y in range(1995,2025) for i in range((date(y,12,20)-date(y,9,1)).days+1)]; ga=np.array([.1+.9*g(d.timetuple().tm_yday,[[166,334]]) for d in D]); app=X[:,1]*ga
V={'app':app,'congelado':X[:,0],'mezcla':mezcla('edulis',app,ga,X[:,0])}; o=np.array(list(An.values())); I=np.random.default_rng(1).integers(0,len(o),(5000,len(o))); v_=np.array([(9,15)<=(d.month,d.day)<=(11,30) for d in D])
for w,n in((v_|True,'1-sep a 20-dic'),(v_,'15-sep a 30-nov')):
    P={k:np.array([v[(Y==y)&w].mean() for y in An]) for k,v in V.items()}; d=[spearmanr(P['mezcla'][i],o[i])[0]-spearmanr(P['app'][i],o[i])[0] for i in I]; print('años',n,{k:round(float(spearmanr(v,o)[0]),2) for k,v in P.items()},'mezcla menos app',np.percentile(d,[2.5,97.5]).round(2))
print('semanas',{k:round(float(np.mean([np.nan_to_num(spearmanr([v[(Y==y)&(W==q)].mean() for q in Se[y]],list(Se[y].values()))[0]) for y in Se])),2) for k,v in V.items()})

import json,numpy as np; from scipy.stats import spearmanr
p=json.load(open('predicho.json')); c=json.load(open('cosechas_niscalo.json')); Y=range(1997,2023); o=np.array([c['anios'][str(a)] for a in Y]); g=np.random.default_rng(1); I=g.integers(0,len(o),(4000,len(o))); B={}
print('AÑOS',len(o))
for k,v in p['anios'].items(): v=np.array(v); B[k]=np.array([spearmanr(v[i],o[i])[0] for i in I]); print(f'  {k:15s}{spearmanr(v,o)[0]:.2f}',np.percentile(B[k],[2.5,97.5]).round(2))
for a,b in(('regla','app'),): print('  ',a,'-',b,round(spearmanr(p['anios'][a],o)[0]-spearmanr(p['anios'][b],o)[0],2),np.nanpercentile(B[a]-B[b],[2.5,97.5]).round(2))
print('SEMANAS'); T={}
for a,q in c['semanas'].items():
    s=[x for x in q if x in p['semanas'][a]]; r={k:spearmanr([p['semanas'][a][x][k] for x in s],[q[x] for x in s])[0] for k in p['semanas'][a][s[0]]}; [T.setdefault(k,[]).append(x) for k,x in r.items()]; print('  ',a,len(s),{k:round(float(x),2) for k,x in r.items()})
print('  media',{k:round(float(np.mean(v)),2) for k,v in T.items()})

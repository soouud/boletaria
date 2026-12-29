import sys; sys.argv=['x']
from b1_boletus_misma_regla import *; from app import dyn; from boletus_madrid.config import load_species_profiles; from scipy.stats import spearmanr; import run_honest_validation as hv; from numpy.lib.stride_tricks import sliding_window_view as sw
import app; app.FCC['edulis']=60.; pr=load_species_profiles()['edulis']; f=json.load(open('bol_regla.json')); c=np.array(f['c']); cu=curva(np.array(f['Q']['edulis']))
W=np.load(S+'bol2/soria94_24.npz'); n=W['p'].shape[1]; days=[date(1994,1,1)+timedelta(days=i) for i in range(n)]; dy=np.array([x.timetuple().tm_yday for x in days]); yy=np.array([x.year for x in days]); O=[]
for k in(0,1):
    P,Tm,Tn,Tx,So,Sm=[np.nan_to_num(W[q][k].astype(float)) for q in('p','t','tn','tx','st','sm')]; dz=-1.5; g=sh.compute_signals(P,Tm+dz,Tn+dz); t=(g['temp20']-10)/5; s=np.c_[cu[dy-1],g['rain45'],t,t**2]@c
    I=np.arange(60,n); B=np.zeros((n,50)); B[60:]=np.c_[sw(P,46)[I-45][:,::-1],sw(So+dz,5)[I-4].mean(1),sw(So+dz,5)[I-4].min(1),Sm[I],sw(hv._hargreaves(Tm,Tn,Tx,41.9,dy),7)[I-6].mean(1)]; O.append(dict(regla=np.exp(s),app=dyn(B,dy,pr,'edulis',gate=False),lluvia45=np.nan_to_num(g['rain45'])))
O={k:np.mean([o[k] for o in O],0) for k in O[0]}; H=json.load(open(S+'bol2/cosechas_cesefor.json')); md=np.array([x.month*100+x.day for x in days]); v=(md>=915)&(md<=1130); Y=[int(a) for a in H['anios'] if 1995<=int(a)<=2024]; o=np.array([H['anios'][str(a)] for a in Y]); G=np.random.default_rng(1).integers(0,len(o),(3000,len(o))); BB={}
for k in O: x=np.array([np.nanmean(O[k][v&(yy==a)]) for a in Y]); BB[k]=np.array([spearmanr(x[i],o[i])[0] for i in G]); print('años',k,len(Y),round(spearmanr(x,o)[0],2),np.nanpercentile(BB[k],[2.5,97.5]).round(2))
print('regla-app',np.nanpercentile(BB['regla']-BB['app'],[2.5,97.5]).round(2)); iso=[x.isocalendar() for x in days]; R_={k:[] for k in O}
for a,w in H['semanas'].items():
    ws=[int(s) for s in w]; 
    for k in O: m=[np.nanmean([O[k][i] for i in range(n) if iso[i][0]==int(a) and iso[i][1]==s]) for s in ws] if int(a)<2025 else []; R_[k].append(spearmanr(m,[w[str(s)] for s in ws])[0])
print('semanas',{k:(np.round(v,2).tolist(),round(float(np.mean(v)),2)) for k,v in R_.items()})

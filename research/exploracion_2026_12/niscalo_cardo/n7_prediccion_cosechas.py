from e6 import curva; from e2 import *; import run_honest_validation as hv; from numpy.lib.stride_tricks import sliding_window_view as sw; from scipy.stats import spearmanr
fi=json.load(open('final4.json')); c=np.array(fi['c']); W=np.load('almazan94_24.npz'); n=W['p'].shape[1]; days=[date(1994,1,1)+timedelta(days=i) for i in range(n)]; dy=np.array([x.timetuple().tm_yday for x in days]); yy=np.array([x.year for x in days]); O=[]
for q in(0,1):
    P,Tm=[np.nan_to_num(W[k][q].astype(float)) for k in('p','t')]; Tn,Tx,So,Sm=[np.nan_to_num(W[k][q].astype(float)) for k in('tn','tx','st','sm')]; sg=sh.compute_signals(P,Tm,Tn); t=(sg['temp20']-10)/5; s=np.c_[curva(np.array(fi['Q']['niscalo']),'niscalo')[dy-1],sg['rain45'],t,t**2]@c
    I=np.arange(60,n); BB=np.zeros((n,50)); BB[60:]=np.c_[sw(P,46)[I-45][:,::-1],sw(So,5)[I-4].mean(1),sw(So,5)[I-4].min(1),Sm[I],sw(hv._hargreaves(Tm,Tn,Tx,41.5,dy),7)[I-6].mean(1)]
    O.append(dict(regla=np.minimum(1,np.exp(s-fi['top']['niscalo'])),app=dyn(BB,dy,PR['niscalo'],'niscalo')))
O={k:np.mean([o[k] for o in O],0) for k in O[0]}; md=np.array([x.month*100+x.day for x in days]); v=(md>=915)&(md<=1220); Y=list(range(1997,2023)); sem={}
for i,x in enumerate(days):
    a,s_,_=x.isocalendar()
    if a>=2019 and s_>=36: sem.setdefault(a,{}).setdefault(s_,[]).append(i)
json.dump(dict(anios={k:[float(O[k][v&(yy==a)].mean()) for a in Y] for k in O},semanas={a:{s_:{k:float(np.nanmean(O[k][i])) for k in O} for s_,i in q.items()} for a,q in sem.items()}),open('predicho.json','w'))

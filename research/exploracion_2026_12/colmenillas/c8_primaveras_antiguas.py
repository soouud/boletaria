"""¿La nota media de cada primavera (1984-2009) va con cuántas colmenillas se citaron, entre todas las citas de hongos?"""
from com import *; import requests; from concurrent.futures import ThreadPoolExecutor; from scipy.stats import rankdata
import examine_blind_morel as ex; from boletus_madrid.model import blind_morel as bm
if __name__=='__main__':
    Y=range(1984,2010); C=ex.citations(1984,2009); cel=lambda c:(round(c['lat']*4)/4,round(c['lon']*4)/4); cells=sorted({cel(c) for c in C}); p,t=ex.weather(cells,1983,2009); p,t=ex.rolling(p,29),ex.rolling(t,20)/20; d0=date(1983,1,1); rule=bm.load_rule()
    def hongos(j):
        y,z=j; q=dict(taxonKey=5,country='ES',year=y,month='2,6',hasCoordinate='true',limit=0); q.update(dict(decimalLatitude='40,42.6',decimalLongitude='-7,-1.6') if z else {}); return j,requests.get(ex.GBIF,params=q,timeout=60).json()['count']
    with ThreadPoolExecutor(8) as pool: H=dict(pool.map(hongos,[(y,z) for y in Y for z in(0,1)]))
    f=lambda a,b:np.corrcoef(rankdata(a),rankdata(b))[0,1]; g=np.random.default_rng(1)
    for n,z in(('centro',1),('España',0)):
        q=[c for c in C if c['centre'] or not z]; k=sorted({cells.index(cel(c)) for c in q}); s=[]
        for y in Y: i=np.arange((date(y,3,1)-d0).days,(date(y,5,31)-d0).days+1); s.append(np.minimum(1,np.exp(bm.log_score(rule,60+np.arange(len(i)),p[np.ix_(k,i)],t[np.ix_(k,i)]))).mean())
        r=[sum(c['day'].year==y for c in q)/H[y,z] for y in Y]; a=f(s,r); print(n,'correlación de rangos',round(a,2),'por azar',np.mean([f(g.permutation(s),r)>=a for _ in range(4000)]).round(2))

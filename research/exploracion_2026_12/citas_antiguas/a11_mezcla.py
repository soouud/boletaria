"""La mezcla tal como está en la app (model/when_blend.py), con citas modernas no usadas para ajustar y con las antiguas."""
from lee import *; import sys; sys.path.insert(0,RP+'src'); from boletus_madrid.model import when_blend as wb
def mezcla(sp,app,tope,cong): return np.array([min(a*wb.factor(a,wb.level_from_score(sp,c)),g) for a,g,c in zip(app,tope,cong)])
if __name__=='__main__':
    R={}
    for q in('modernas','viejas'):
        F=[]
        for r in json.load(open(S+f'vec_{q}.json')):
            if q=='modernas' and not(r['centro'] or not r['libre']): continue
            v=r['v']; a,g,c=(np.array(v[k]) for k in('app','gate','cong')); x=mezcla(r['g'],a,g,c); i=1; d=dict(g=r['g'],y=r['y'],cen=r['centro'])
            for t,n in v['n'].items(): d[t]=[float(np.mean((z[0]>z[i:i+n])+.5*(z[0]==z[i:i+n]))) for z in(a,x)]; i+=n
            F.append(d)
        for sp in SP[:4]+['boletus','centro']:
            for t in('Ds','A'):
                z=[r for r in F if t in r and(r['g']==sp or sp=='boletus' or sp=='centro' and r['cen'])]; u=[r['y'] for r in z]; A,M=(np.array([r[t][k] for r in z]) for k in(0,1)); R[f'{q} {sp} {t}']=dict(citas=len(z),antes=round(float(A.mean()),3),mezcla=round(float(M.mean()),3),diferencia=[round(float(e),3) for e in bo(M,u,A)]); print(q,sp,t,R[f'{q} {sp} {t}'])
    json.dump(R,open(S+'mezcla.json','w'),ensure_ascii=False,indent=1)

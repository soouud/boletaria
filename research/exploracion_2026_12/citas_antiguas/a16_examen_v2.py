"""Examen de la segunda versión: fórmula con soft_limits y mezcla v2, frente a la primera y al calendario. v1.json: las tablas de la primera versión, del historial de git."""
from a15_variantes import *; import json,pickle; from boletus_madrid.model import when_blend as wb
T2=wb.load_tables()['species']; T1={s:{k:np.array(v) for k,v in t.items()} for s,t in json.load(open(S+'v1.json'))['species'].items()}; CAL=pickle.load(open(S+'cal.pkl','rb')); SPB=['edulis','pinophilus','aereus','reticulatus']
def mez(T,sp,a,g,c): L=np.interp(c,T[sp]['frozen'],T[sp]['app']); return np.minimum(a*np.minimum(.5+.5*(L+.3)/(a+.3),2.),g)
R={}
for q in ('modernas','viejas'):
    F=[]
    for r in json.load(open(S+f'pz_{q}.json')):
        if q=='modernas' and not(r['centro'] or not r['libre']): continue
        v=r['v']; P=np.array(v['P']); ga,c,ok=(np.array(v[k]) for k in('gate','cong','ok')); sp=r['g']; a=nota(P,sp)*ga; b=nota(P,sp,**VAR['freno suave'])*ga; M={'formula_antes':a,'formula_ahora':b,'mezcla_antes':mez(T1,sp,a,ga,c),'mezcla_ahora':mez(T2,sp,b,ga,c),'congelado':c}; i=1; d=dict(g=sp,y=r['y'],cen=r['centro'],z=(a[0]==0,b[0]==0))
        for t,n in v['n'].items():
            s=ok[i:i+n]==1
            if s.sum()>=8:
                d[t]={k:float(np.mean((z[0]>z[i:i+n][s])+.5*(z[0]==z[i:i+n][s]))) for k,z in M.items()}
                if t=='Ds': x=CAL[sp][r['doy']-1]; w=CAL[sp][np.array(r['ctrl_doy'])[s]-1]; d[t]['calendario']=float(np.mean((x>w)+.5*(x==w)))
            i+=n
        F.append(d)
    for sp in SPB+['boletus','centro']:
        S_=[r for r in F if r['g']==sp or sp=='boletus' or sp=='centro' and r['cen']]; 
        for t,nm in (('Ds','temporada'),('A','años')):
            z=[r for r in S_ if t in r]; u=[r['y'] for r in z]; g=lambda k:np.array([r[t][k] for r in z]); o={'citas':len(z),**{k:round(float(g(k).mean()),3) for k in z[0][t]}}
            o['mejora_de_la_mezcla']=[round(float(x),3) for x in bo(g('mezcla_ahora'),u,g('mezcla_antes'))]; o['mezcla_ahora_menos_formula_de_antes']=[round(float(x),3) for x in bo(g('mezcla_ahora'),u,g('formula_antes'))]
            if t=='Ds': o['mezcla_ahora_menos_calendario']=[round(float(x),3) for x in bo(g('mezcla_ahora'),u,g('calendario'))]
            R[f'{q} {sp} {nm}']=o
        R[f'{q} {sp} nota 0 el día de la cita']=dict(antes=round(float(np.mean([r['z'][0] for r in S_])),3),ahora=round(float(np.mean([r['z'][1] for r in S_])),3))
json.dump(R,open(S+'final.json','w'),ensure_ascii=False,indent=1)
for k in R:
    if 'boletus' in k or 'centro' in k: print(k,R[k])
for k in R:
    if 'boletus' not in k and 'centro' not in k and 'nota' not in k: print(k,R[k]['mezcla_antes'],R[k]['mezcla_ahora'],R[k]['mejora_de_la_mezcla'],R[k].get('calendario'))

"""Los boletus de hoy, región a región: ¿acierta donde todavía no estamos? Misma cuenta que a16, separada por comarcas de data/repositorio/comarcas.csv.
Necesita las notas de cada día que deja a14 (pz_modernas.json). Escribe data/validation/boletus_por_region.json."""
import sys; from pathlib import Path; AQUI=Path(__file__).resolve(); sys.path[:0]=[str(AQUI.parent),str(AQUI.parents[1]),str(AQUI.parents[1]/'citas_antiguas')]
exec((AQUI.parents[1]/'citas_antiguas'/'a16_examen_v2.py').read_text().split('R={}')[0])
import csv,math
C=list(csv.DictReader(open(AQUI.parents[3]/'data/repositorio/comarcas.csv')))
def com(la,lo):
    d,k=min((math.hypot((la-float(c['lat']))*111.2,(lo-float(c['lon']))*111.2*math.cos(math.radians(la))),c['comarca']) for c in C); return k if d<=22 else ''
F=[]
for r in json.load(open(S+'pz_modernas.json')):
    if not(r['centro'] or not r['libre']): continue
    v=r['v']; P=np.array(v['P']); ga,c,ok=(np.array(v[k]) for k in('gate','cong','ok')); sp=r['g']; b=nota(P,sp,**VAR['freno suave'])*ga; h=mez(T2,sp,b,ga,c); i=1; d=dict(k=com(r['lat'],r['lon']),y=r['y'],pt=r['c'],la=r['lat'],lo=r['lon'])
    for t,n in v['n'].items():
        s=ok[i:i+n]==1
        if s.sum()>=8:
            a=lambda z:float(np.mean((z[0]>z[i:i+n][s])+.5*(z[0]==z[i:i+n][s]))); d[t]=a(h)
            if t=='Ds': x=CAL[sp][r['doy']-1]; w=CAL[sp][np.array(r['ctrl_doy'])[s]-1]; d['cal']=float(np.mean((x>w)+.5*(x==w)))
        i+=n
    F.append(d)
N={c['comarca']:c['nombre'] for c in C}
G={'Navarra (Ultzama, Erro, Baztan, Irati)':lambda r:r['k'] in('ultzama','erro','baztan','irati'),'  Ultzama–Basaburua':lambda r:r['k']=='ultzama','  Erro–Roncesvalles':lambda r:r['k']=='erro','  Baztan–Bidasoa':lambda r:r['k']=='baztan','Aralar':lambda r:r['k']=='aralar','País Vasco':lambda r:r['k'] in('gorbeia','izki','urkiola'),'La Rioja y Urbión':lambda r:r['k'] in('cameros','ezcaray','soria_urbion','soria_pinar_grande','burgos_pinares'),
'Pirineo catalán':lambda r:r['k'] in('bergueda','ripolles','solsones','cerdanya','pallars','aran'),'Montseny':lambda r:r['k']=='montseny','Pirineo aragonés':lambda r:r['k'] in('jacetania','sobrarbe','roncal'),'Moncayo':lambda r:r['k']=='moncayo','Guadarrama (hoy)':lambda r:r['k'] in('guadarrama_lozoya','alto_guadarrama','sierra_rincon','segovia_montes'),'Todas':lambda r:True}
rng=np.random.default_rng(1); O={}
for n,f in G.items():
    o=[]
    for t in('Ds','cal','A'):
        z=[r for r in F if f(r) and t in r]
        if len(z)<15: o.append((len(z),)); continue
        x=np.array([r[t] for r in z]); y=np.array([r['y'] for r in z]); u=np.unique(y); ix={q:np.flatnonzero(y==q) for q in u}; bs=[x[np.concatenate([ix[q] for q in rng.choice(u,len(u))])].mean() for _ in range(600)]
        o.append((len(z),round(float(x.mean()),2),round(float(np.percentile(bs,2.5)),2),round(float(np.percentile(bs,97.5)),2)))
    O[n.strip()]=o; print(f'{n:42}',*o)
json.dump(dict(_que_es="AUC emparejado de la nota de boletus de hoy (0,5 azar), citas de 2010 a 2026 que ningún modelo usó. Cada terna: valor e IC95 por años. temporada: frente a días con buscadores de setas; año: frente a la misma fecha de otros años. Radio de 22 km",
 regiones={n:dict(citas=a[0],temporada=a[1:],calendario=b[1:],año=c[1:]) for n,(a,b,c) in O.items()}),open(AQUI.parents[3]/'data/validation/boletus_por_region.json','w'),ensure_ascii=False,indent=1)

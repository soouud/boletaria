from lee import *
O={k:json.load(open(S+f'comb_{k}.json')) for k in('viejas','modernas')}; sal=json.load(open(S+'salidas.json')); g=np.random.default_rng(2); BOL=SP[:4]; es=lambda r,sp:r['g']==sp or sp=='boletus' and r['g'] in BOL
print('== DIFERENCIAS (antiguas, España+Portugal)')
for sp in SP+['boletus']:
    for t in('Ds','A'):
        q=[r for r in O['viejas'] if es(r,sp) and t in r]; u=[r['y'] for r in q]; L=[('app','calendario')]+([('congelado','calendario'),('congelado','app')] if sp not in('niscalo','cardo') else [])
        print(f'{sp:12s}{t:3s}',' | '.join('%s-%s %+.3f (%+.3f,%+.3f)'%(a,b,*bo([r[t][a] for r in q],u,[r[t][b] for r in q])) for a,b in L))
print('\n== N1: ¿cabe en lo que saldría con tan pocas citas si el modelo fuera igual de bueno que con las modernas?')
N1={}
for sp in SP+['boletus']:
    for m in('app','congelado'):
        if m=='congelado' and sp in('niscalo','cardo'): continue
        for t in('Ds','A'):
            q=[r for r in O['viejas'] if es(r,sp) and t in r]; w=[r for r in O['modernas'] if es(r,sp) and t in r and(r['centro'] or not r['libre'])]; yo=np.array([r['y'] for r in w]); v=np.array([r[t][m] for r in w]); by=[v[yo==y] for y in np.unique(yo)]; n=np.unique([r['y'] for r in q],return_counts=True)[1]; x=[]
            for _ in range(2000): x.append(np.mean(np.concatenate([g.choice(by[g.integers(len(by))],k) for k in n])))
            old=np.mean([r[t][m] for r in q]); a,b=np.percentile(x,[5,95]); N1[f'{sp} {m} {t}']=[round(float(z),3) for z in(v.mean(),old,a,b)]; print(f"{sp:12s}{m:10s}{t:3s} modernas {v.mean():.2f} | antiguas {old:.2f} | esperable {a:.2f}-{b:.2f}  {'cabe' if a<=old<=b else 'PEOR de lo esperable' if old<a else 'MEJOR de lo esperable'}")
print('\n== N2: calidad de las citas antiguas (media de app; congelado en boletus)')
def grupo(r): return dict(precision='<=1 km' if (r['unc'] or 1e9)<=1000 else 'sin dato o peor',tipo='herbario' if r['bor']=='PRESERVED_SPECIMEN' else 'observación',salida='colectiva (>=10 setas)' if sal.get(f"{r['iso']}|{round(r['lat'],3)}|{round(r['lon'],3)}",0)>=10 else 'suelta')
N2={}
for sp in('boletus','niscalo','cardo'):
    for k in('precision','tipo','salida'):
        for val in sorted({grupo(r)[k] for r in O['viejas']}):
            q=[r for r in O['viejas'] if es(r,sp) and grupo(r)[k]==val]; s=[]
            for t in('Ds','A'):
                z=[r for r in q if t in r]
                if len(z)>=15: m='congelado' if sp=='boletus' else 'app'; s.append(f"{t} n={len(z)} {f3(bo([r[t][m] for r in z],[r['y'] for r in z]))}"); N2[f'{sp} {k} {val} {t}']=[len(z)]+[round(float(e),3) for e in bo([r[t][m] for r in z],[r['y'] for r in z])]
            print(f'{sp:9s}{k:10s}{val:24s}',' | '.join(s))
json.dump(dict(N1=N1,N2=N2),open('n12.json','w'),ensure_ascii=False,indent=1)

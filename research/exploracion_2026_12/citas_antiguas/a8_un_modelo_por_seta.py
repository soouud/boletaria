from lee import *
O={k:json.load(open(S+f'comb_{k}.json')) for k in('viejas','modernas')}; BOL=SP[:4]; res={}
def media(q,m): return [np.mean([r[t][m] for t in('Ds','A') if t in r]) for r in q]
for sp in SP:
    M=[r for r in O['modernas'] if r['g']==sp and(r['centro'] or not r['libre']) and 'Ds' in r]; V=[r for r in O['viejas'] if r['g']==sp and 'Ds' in r]; ks=[m for m in M[0]['Ds'] if m!='app_st']
    a={m:(np.mean([r['Ds'][m] for r in M]),np.mean([r['A'][m] for r in M])) for m in ks}; b={m:(np.mean([r['Ds'][m] for r in V]),np.mean([r['A'][m] for r in V])) for m in ks}; el=max(a,key=lambda m:sum(a[m])); u=[r['y'] for r in V]; d=bo(media(V,el),u,media(V,'app'))
    print(f"\n{sp}: elegida con modernas -> {el}; en antiguas frente a la app {d[0]:+.3f} ({d[1]:+.3f},{d[2]:+.3f})"); 
    for m in sorted(ks,key=lambda m:-sum(a[m])): print(f"   {m:12s} modernas Ds {a[m][0]:.2f} A {a[m][1]:.2f} | antiguas Ds {b[m][0]:.2f} A {b[m][1]:.2f}")
    res[sp]=dict(elegida=el,frente_a_la_app_en_antiguas=[round(float(x),3) for x in d],tabla={m:[round(float(x),3) for x in(*a[m],*b[m])] for m in ks})
V=[r for r in O['viejas'] if r['g'] in BOL and 'Ds' in r]; M=[r for r in O['modernas'] if r['g'] in BOL and 'Ds' in r and(r['centro'] or not r['libre'])]
for nm,q in(('modernas',M),('antiguas',V)):
    u=[r['y'] for r in q]
    for m in('congelado','app+cong','cong+cal','app+cal','receta'):
        print('boletus juntos',nm,m,'- app:',' '.join(f"{t} {bo([r[t][m] for r in q],u,[r[t]['app'] for r in q])[0]:+.3f} ({bo([r[t][m] for r in q],u,[r[t]['app'] for r in q])[1]:+.3f},{bo([r[t][m] for r in q],u,[r[t]['app'] for r in q])[2]:+.3f})" for t in('Ds','A')))
json.dump(res,open('elige.json','w'),ensure_ascii=False,indent=1)

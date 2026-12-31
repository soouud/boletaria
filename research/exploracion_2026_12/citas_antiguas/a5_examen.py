from lee import *; import sys
O=json.load(open(S+f'comb_{sys.argv[1]}.json')); Z={'ES+PT':lambda r:True,'centro':lambda r:r['centro'],'nunca usadas para ajustar':lambda r:r['centro'] or not r['libre']}
for z,f in Z.items():
    print('##',z)
    for sp in SP+['boletus']:
        for t in('Ds','A'):
            q=[r for r in O if f(r) and t in r and (r['g']==sp or sp=='boletus' and r['g'] in SP[:4])]
            if len(q)<8: continue
            u=[r['y'] for r in q]; print(f"{sp:12s}{t:3s} n={len(q):4d} años {len(set(u)):2d}",' | '.join(f"{m} {f3(bo([r[t][m] for r in q],u))}" for m in('app','congelado','receta','calendario','lluvia45') if m in q[0][t]))

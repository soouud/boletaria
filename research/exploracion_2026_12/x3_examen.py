# Compara las predicciones selladas con las cosechas. Las cifras de Cesefor no están en el repositorio:
# cosechas_cesefor.json se rellena a mano desde los partes de Micocyl {'semanas': {año: {semana: kg}}, 'anios': {año: kg}}
import rutas
import json,numpy as np; from scipy.stats import spearmanr
p=json.load(open('predicciones_examen.json'))
C=json.load(open('cosechas_cesefor.json')); S={int(y):{int(k):v for k,v in d.items()} for y,d in C['semanas'].items()}; A={int(k):v for k,v in C['anios'].items()}
K=('modelo','calendario','app','lluvia45'); print('SEMANAS: correlación de rangos dentro de cada año'); T={k:[] for k in K}
for y,d in S.items():
    ws=[w for w in d if f'{y}-{w:02d}' in p['semana']]; o=[d[w] for w in ws]; r={k:spearmanr([p['semana'][f'{y}-{w:02d}'][k] for w in ws],o)[0] for k in K}; [T[k].append(r[k]) for k in K]; m=max(d,key=d.get); print(y,len(ws),'semanas',{k:round(float(v),2) for k,v in r.items()},'| semana pico real',m,'modelo',max(ws,key=lambda w:p['semana'][f'{y}-{w:02d}']['modelo']),'calendario',max(ws,key=lambda w:p['semana'][f'{y}-{w:02d}']['calendario']))
print('media',{k:round(float(np.mean(v)),3) for k,v in T.items()})
rng=np.random.default_rng(1); ys=list(A); o=np.array([A[y] for y in ys]); X={k:np.array([p['anio'][str(y)][k] for y in ys]) for k in('modelo','app','lluvia')}
print('\nAÑOS 1995-2022',{k:round(float(spearmanr(v,o)[0]),3) for k,v in X.items()}); I=rng.integers(0,28,(5000,28)); f=lambda v,i:spearmanr(v[i],o[i])[0]; B={k:np.array([f(v,i) for i in I]) for k,v in X.items()}
for k in X: print('  ',k,np.percentile(B[k],[2.5,97.5]).round(2))
for k in('lluvia','app'): print('   modelo menos',k,round(float(spearmanr(X['modelo'],o)[0]-spearmanr(X[k],o)[0]),3),np.percentile(B['modelo']-B[k],[2.5,97.5]).round(2))
R=lambda v:np.argsort(np.argsort(v)); X['modelo+lluvia (exploración)']=R(X['modelo'])+R(X['lluvia']); X['app+lluvia (exploración)']=R(X['app'])+R(X['lluvia'])
print(); [print(k,round(float(spearmanr(v,o)[0]),3)) for k,v in X.items()]
D=np.array(T['modelo'])-np.array(T['calendario']); print('semanas, modelo menos calendario por año',D.round(2),'modelo menos app',(np.array(T['modelo'])-np.array(T['app'])).round(2))
json.dump({'semanas_media':{k:round(float(np.mean(v)),3) for k,v in T.items()},'semanas_por_anio':{str(y):{k:round(float(T[k][i]),2) for k in K} for i,y in enumerate(S)},'anios':{k:round(float(spearmanr(X[k],o)[0]),3) for k in('modelo','app','lluvia')},'anios_ic95':{k:[round(float(q),2) for q in np.percentile(B[k],[2.5,97.5])] for k in B},'modelo_menos_lluvia_ic95':[round(float(q),2) for q in np.percentile(B['modelo']-B['lluvia'],[2.5,97.5])]},open('resultado_examen.json','w'),indent=1,ensure_ascii=False)

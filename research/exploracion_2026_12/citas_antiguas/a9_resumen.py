from lee import *
O={k:json.load(open(S+f'comb_{k}.json')) for k in('viejas','modernas')}; el=json.load(open('elige.json')); n12=json.load(open('n12.json')); b=lambda q:[round(float(x),3) for x in q]; res={}
for sp in SP:
    for t in('Ds','A'):
        q=[r for r in O['viejas'] if r['g']==sp and t in r]; u=[r['y'] for r in q]; d=res.setdefault(sp,{}).setdefault('temporada' if t=='Ds' else 'año',dict(citas=len(q),años=len(set(u))))
        for m in [m for m in('app','congelado','receta','calendario','lluvia45') if m in q[0][t]]: d[m]=b(bo([r[t][m] for r in q],u))
        d['app_menos_calendario']=b(bo([r[t]['app'] for r in q],u,[r[t]['calendario'] for r in q]))
        if 'congelado' in q[0][t]: d['congelado_menos_app']=b(bo([r[t]['congelado'] for r in q],u,[r[t]['app'] for r in q]))
    q=[r for r in O['viejas'] if r['g']==sp and r['centro']]; res[sp]['centro']={t:dict(citas=sum(t in r for r in q),**{m:b(bo([r[t][m] for r in q if t in r],[r['y'] for r in q if t in r])) for m in('app','congelado','calendario') if m in q[0]['A']}) for t in('Ds','A')}
ruido={}
import re,glob
for f in glob.glob('n3_*.log'):
    for l in open(f):
        m=re.match(r"(\w+) \('(\w+)', (\d+)\) (\{.*\})",l)
        if m: ruido[f'{m[1]} {m[2]} {m[3]}']=eval(m[4])
json.dump({'_que_es':'Examen con citas de 1975-2009, nunca usadas, de los modelos que ya existían el 2026-12-31. AUC emparejado por cita, 0,5 es azar; [media, IC95 bajo, alto] remuestreando años. temporada: frente a 30 días con citas de hongos a 50 km el mismo año. año: frente a la misma fecha de otros años. España y Portugal','examen':res,'n1_modernas_antiguas_y_rango_esperable_90':n12['N1'],'n2_calidad':n12['N2'],'n3_ruido_a_proposito_en_citas_modernas':ruido,'un_modelo_por_seta':el},open(RP+'data/validation/old_citations_exam.json','w'),ensure_ascii=False,indent=1); print(sorted(ruido.items()))

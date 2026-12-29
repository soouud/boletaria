from rutas_heladas import RP, AEMET
import json,numpy as np; from datetime import date,timedelta
import importlib.util,sys,io,contextlib
sys.argv=['x']
with contextlib.redirect_stdout(io.StringIO()): 
    from h2_comparar import GT,Z,P,HS,IX,y0,x0,O,horas,C,OLD,CubicSpline
    from h3_reajuste import aj,ok as OKp,old,v22
Q=dict(np.load('icon.npz')); HH=Q.pop('HH'); zz=list(Z)
new=np.clip(aj(OKp,old,20),-2.2,1.4).round(2); print('nueva',dict(zip(zz,new)))
def tabla(rows,nm):
    R=np.array(rows); n=R[:,0].astype(int); o=R[:,3]<=0; print(nm,len(R),'heladas',int(o.sum()))
    for t,f in(('sin',np.zeros(8)),('v2.2',v22),('nueva',new)):
        p=R[:,2]+f[n]; q=p<=0; print(f'   {t:6s} detecta {100*(o&q).sum()/o.sum():.0f} %, avisos buenos {100*(o&q).sum()/max(q.sum(),1):.0f} %, F1 {2*(o&q).sum()/(o.sum()+q.sum()):.2f}, error {np.abs(p-R[:,3]).mean():.2f}, sesgo {(p-R[:,3]).mean():+.2f}')
for ks in((1,2,3),(0,)):
    r=[]
    for n,z in enumerate(zz):
        el,bl=GT[z][:2]
        for k in ks:
            for i in range(80):
                D=date(2026,10,1)+timedelta(days=i); a=Q.get(str(D-timedelta(days=k))); ob=bl.get(str(D),{}).get('temp_min_c')
                if a is None or ob is None: continue
                off=1 if D>=date(2026,10,25) else 2; h=np.arange(24*k-off,24*k-off+24); h=h[(h>=0)&(h<=78)]; x=a[n][h]
                if len(x)<20 or not np.isfinite(x).all(): continue
                r.append((n,k,x.min()-.0065*(el-HH[n]),ob))
    tabla(r,f'ICON-EU, días +{ks}')
r=[]
for n,z in enumerate(zz):
    el,bl=GT[z][:2]
    for k in(1,2,3,4):
        for i in range(80):
            D=date(2026,10,1)+timedelta(days=i); d=D-timedelta(days=k); ob=bl.get(str(D),{}).get('temp_min_c'); m='ecmwf_ifs025'; a=horas(m,d,'temperature_2m',n)
            if a is None or ob is None: continue
            off=1 if D>=date(2026,10,25) else 2; x=CubicSpline(a[0],a[1])(np.arange(24*k-off,24*k-off+24)); r.append((n,k,x.min()-.0065*(el-float(HS[m][IX[n][0]-y0,IX[n][1]-x0])),ob))
tabla(r,'ECMWF, días +1 a +4'); json.dump(dict(zip(zz,map(float,new))),open('nueva.json','w'))

"""Variantes de la fórmula de los boletus a partir de las piezas de a14. La elegida es «freno suave» (soft_limits en config/species_profiles.yaml).
Se escribieron antes de medir: sin cero seco, sin castigo agua, las dos, nada a cero. Las demás son combinaciones posteriores."""
from lee import *; import sys; sys.path.insert(0,RP+'src')
from boletus_madrid.config import load_species_profiles; from boletus_madrid.model.suitability import smooth_trapezoid as tz
PR=load_species_profiles()
def nota(P,sp,seco=0.,humedo=True,frio=0.,freno=0.,doble=True,suave=0.):
    """seco: suelo mínimo de la pieza de humedad (0 = corte a cero, como hoy). humedo=False: el exceso de agua no resta. frio: mínimo de la temperatura"""
    p=PR[sp]; st,sm,api,rt,fr=(P[...,i] for i in range(5)); sm=np.clip(sm if doble else sm-.0014*(api-35.),.05,.52); t=p['soil_temp_c']; T=tz(st,t['min'],t['opt_low'],t['opt_high'],t['max']); q=p['api_mm']; l,h=p['soil_moisture_opt']
    if humedo: ap=tz(api,q['min'],q['opt_low'],q['opt_high'],q['max']); ms=tz(sm,l*.55,l,h,min(h*1.45,.55))
    else: ap=tz(api,q['min'],q['opt_low'],9e8,1e9); ms=tz(sm,l*.55,l,8.,9.)
    c0=(T<=.02) if frio==0 else np.zeros(T.shape,bool); c1=(ms<=.02) if seco==0 else np.zeros(T.shape,bool)
    d=np.maximum(T,max(frio,1e-6))**.34*np.maximum(ms,max(seco,1e-6))**.26*np.maximum(ap,.12)**.18*np.maximum(.15+.85*rt*fr,1e-6)**.22
    if suave: d=d*np.clip(T/suave,0,1); c0=np.zeros(T.shape,bool)
    return np.where(c0|c1,0,d)*(np.clip(P[...,5]/freno,0,1) if freno else 1)
N=dict(seco=.12,humedo=False,freno=10.)
VAR={'antes':{},'sin cero seco':dict(seco=.12),'sin castigo agua':dict(humedo=False),'las dos':dict(seco=.12,humedo=False),'nada a cero':dict(seco=.12,humedo=False,frio=.05),'dos+freno':N,'sin doble lluvia':dict(doble=False),'todo':dict(N,doble=False),'todo suave':dict(N,doble=False,suave=.1),'freno suave':dict(N,suave=.1)}

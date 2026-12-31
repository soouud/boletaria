"""Los datos van en data/raw/exploracion/expansion, fuera del repositorio."""
import os
from pathlib import Path
RP = Path(__file__).resolve().parents[3]
(RP / "data/raw/exploracion/expansion").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/expansion")
import json
E=json.load(open('especies.json')); H=['Boletus edulis','Boletus pinophilus','Boletus aereus','Boletus reticulatus','Lactarius deliciosus','Pleurotus eryngii']
f=lambda L:[sum(E[s]['mes_centro'].get(str(m),0) for s in L) for m in range(1,13)]
h=f(H); print('hoy',h,'ene-abr %',round(100*sum(h[:4])/sum(h),1))
G={'Rebozuelo':['Cantharellus cibarius','Cantharellus pallens'],'Trompetas y angula':['Craterellus cornucopioides','Craterellus lutescens','Craterellus tubaeformis'],'Lengua de vaca':['Hydnum repandum'],'Senderuela':['Marasmius oreades'],'Perrechico':['Calocybe gambosa'],'Marzuelo':['Hygrophorus marzuolus'],'Colmenillas':['Morchella'],'Parasol':['Macrolepiota procera'],'Negrilla':['Tricholoma terreum'],'Capuchina':['Tricholoma portentosum'],'Oronja':['Amanita caesarea']}
for n,L in G.items():
    x=f(L); t=sum(x); es=[sum(E[s]['mes'].get(str(m),0) for s in L) for m in range(1,13)]; te=sum(es)
    print(f"{n:20s} centro {t:4d} España {sum(E[s]['es2010'] for s in L):5d} libres {sum(E[s]['libres_ajuste'] for s in L):4d} | centro ene-abr {100*sum(x[:4])/t:3.0f} may-jun {100*sum(x[4:6])/t:3.0f} jul-ago {100*sum(x[6:8])/t:3.0f} sep-nov {100*sum(x[8:11])/t:3.0f} dic {100*x[11]/t:3.0f} | España ene-abr {100*sum(es[:4])/te:3.0f} may-jun {100*sum(es[4:6])/te:3.0f} dic {100*es[11]/te:3.0f}")

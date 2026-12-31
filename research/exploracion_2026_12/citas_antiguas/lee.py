import json,numpy as np
from pathlib import Path; import os
RP=str(Path(__file__).resolve().parents[3])+'/'; S=RP+'data/raw/exploracion/vie/'; os.chdir(S); SP=['edulis','pinophilus','aereus','reticulatus','niscalo','cardo']
def bo(x,u,ref=None,n=4000):
    x=np.asarray(x,float); x=x if ref is None else x-np.asarray(ref); k,iv=np.unique(u,return_inverse=True); s=np.bincount(iv,x); c=np.bincount(iv); r=np.random.default_rng(1).integers(0,len(k),(n,len(k))); return x.mean(),*np.percentile(s[r].sum(1)/c[r].sum(1),[2.5,97.5])
f3=lambda q:f'{q[0]:.2f} ({q[1]:.2f}-{q[2]:.2f})'

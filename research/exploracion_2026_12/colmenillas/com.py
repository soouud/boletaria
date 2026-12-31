import sys,os,json,numpy as np,warnings; warnings.filterwarnings('ignore')
from pathlib import Path
RP=str(Path(__file__).resolve().parents[3])+'/'; S=RP+'data/raw/exploracion/'  # las carpetas mor/ y bol2/ cuelgan de aquí
sys.path[:0]=[RP+'src',RP+'scripts',RP+'research/exploracion_2026_12',str(Path(__file__).resolve().parent)]
from datetime import date,timedelta
D0=date(2009,1,1); N=(date(2027,1,1)-D0).days; DOY=np.array([(D0+timedelta(days=i)).timetuple().tm_yday for i in range(N)]); LAST=(date(2026,12,10)-D0).days
di=lambda iso:(date.fromisoformat(iso)-D0).days
gc=lambda la,lo:(int(round((la-36)/.25)),int(round((lo+10)/.25)))
os.makedirs(S+'mor',exist_ok=True); os.chdir(S+'mor')
for _n in ('era','dem'):
    if not os.path.lexists(_n): os.symlink('../bol2/'+_n,_n)

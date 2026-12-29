"""Los datos van en data/raw/exploracion/heladas, fuera del repositorio."""
import os
from pathlib import Path
import sys

RP = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(RP / "scripts"), str(RP / "src"), str(Path(__file__).resolve().parent)]
AEMET = RP / "data/raw/exploracion/aemet/mat.npz"  # la prepara a1_aemet_descarga.py
(RP / "data/raw/exploracion/heladas").mkdir(parents=True, exist_ok=True)
os.chdir(RP / "data/raw/exploracion/heladas")

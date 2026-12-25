"""Deja los datos en data/raw/exploracion (fuera del repositorio) y encuentra el código de la app."""
import os
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "src")]
DATOS = RAIZ / "data" / "raw" / "exploracion"
for d in ("era", "dem"):
    (DATOS / d).mkdir(parents=True, exist_ok=True)
os.chdir(DATOS)

"""El mapa de NAVARRA.md: la nota de Boletus edulis en Ultzama y Erro, con la altitud de Guadarrama y con la corregida. No se dibuja ninguna cita."""
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from scipy.ndimage import uniform_filter

RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src")]
from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.model.engine import BoletusEngine

plt.rcParams.update({"font.family": "Inter", "font.size": 10})
tono = LinearSegmentedColormap.from_list("t", ["#F3E3D8", "#DD9A7C", "#C96442", "#7A2F18"])
Z = load_zones_config(include_hidden=True)
fig, ejes = plt.subplots(2, 2, figsize=(10, 9.2), dpi=160, gridspec_kw=dict(hspace=.08, wspace=.04, height_ratios=[1, 1]))
for fila, (zona, nombre, coto) in enumerate((("navarra_ultzama", "Ultzama", 551), ("navarra_erro", "Erro – Roncesvalles", 561))):
    for col, (titulo, cfg) in enumerate((("Con las alturas de Guadarrama", replace(Z[zona], elevation_shift_m=0.0)), ("Con la altitud según el clima", Z[zona]))):
        e = BoletusEngine(pilot_dir=DATA_DIR / "zones" / zona, cfg=cfg)
        m = 100 * e.evaluate(species="edulis", target_date="2027-10-25", scenario="climatology", use_live_weather=False)["final_suitability"]
        bosque = e.static["host_id"] > .5
        ax = ejes[fila, col]; ax.set_facecolor("#FAF9F5")
        im = ax.imshow(np.where(bosque, m, np.nan), cmap=tono, vmin=0, vmax=90, interpolation="nearest")
        ax.contour(uniform_filter((np.rint(e.static["legal_ref"]) == coto).astype(float), 13), [.45], colors="#2A7AB0", linewidths=1.6)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values(): s.set_color("#CFC9BA")
        if fila == 0: ax.set_title(titulo, fontsize=12.5, fontweight=600, loc="left", color="#191918")
        if col == 0: ax.set_ylabel(nombre, fontsize=12.5, fontweight=600, color="#191918")
        cero = 100 * float((m[bosque] < 10).mean()); ax.text(.015, .02, f"{cero:.0f} % del bosque, con menos de 10", transform=ax.transAxes, fontsize=10.5, color="#191918", bbox=dict(facecolor="#FFFFFF", edgecolor="none", alpha=.88, pad=3))
barra = fig.colorbar(im, ax=ejes, orientation="horizontal", fraction=.028, pad=.025, aspect=42)
barra.set_label("Condiciones para Boletus edulis un 25 de octubre normal. Línea azul: el coto, redondeado. En blanco, sin árboles", fontsize=10.5); barra.outline.set_visible(False)
fig.savefig(RAIZ / "docs/knowledge/expansion/img/navarra_antes_y_despues.png", bbox_inches="tight", facecolor="#FFFFFF")

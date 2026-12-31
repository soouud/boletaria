"""Mapa de permisos de Pinares de Burgos. Uso: PYTHONPATH=src python3 research/exploracion_2026_12/burgos/mapa_permisos.py"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, label

from boletus_madrid.config import CONFIG_DIR, DATA_DIR
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import load_raster_stack

ROOT = Path(__file__).resolve().parents[3]
INK, SOFT, PERMIT, FREE, DOUBT = "#1d2320", "#5b645f", "#257de0", "#00b894", "#b9bdbb"
TOWNS = (("Quintanar", -3.0415, 41.980), ("Canicosa", -3.0405, 41.938), ("Regumiel", -2.985, 41.958), ("Vilviestre", -3.0847, 41.9515),
         ("Palacios", -3.1271, 41.9638), ("Neila", -2.9965, 42.0603), ("Huerta de Arriba", -3.0824, 42.1165))
SHORT = {"Junta de Ledanías": "Ledanías", "Pinares Sur de Burgos": "", "Pinares de Urbión": "Urbión", "Vilviestre del Pinar": "Vilviestre",
         "Demanda-San Millán": "Demanda-\nSan Millán"}
g, st = load_raster_stack(DATA_DIR / "zones/burgos_pinares")
refs = json.loads((CONFIG_DIR / "legal_refs_added.json").read_text(encoding="utf-8"))["refs"]
code, wood = np.rint(st["legal_ref"]).astype(int), st["host_id"] > 0.5
kind = np.where((code > 520) & (code < 540), 0, np.where((code >= 540) & (code < 560), 1, 2))
ext = (g.min_x, g.max_x, g.min_y, g.max_y)
halo = [pe.withStroke(linewidth=3, foreground="white")]
gy, gx = np.gradient(gaussian_filter(st["dem"].astype(float), 0.7), g.resolution_m)
fig = plt.figure(figsize=(8.6, 12.4), facecolor="white")
ax = fig.add_axes((0.03, 0.075, 0.94, 0.835))
ax.imshow(np.clip(0.8 + 0.5 * (gx - gy) * 0.7, 0.35, 1), cmap="gray", vmin=0, vmax=1, extent=ext, alpha=0.5)
ax.imshow(np.ma.masked_where(~wood, kind), cmap=ListedColormap([PERMIT, FREE, DOUBT]), vmin=0, vmax=2, extent=ext, alpha=0.62)
for c in np.unique(code[kind == 0]):
    m = code == c
    ax.contour(m.astype(float), levels=[0.5], colors=INK, linewidths=1.2, extent=ext, origin="upper")
    lab, n = label(m)
    big = lab == 1 + int(np.argmax(np.bincount(lab.ravel())[1:]))
    name = SHORT.get(refs[str(c)]["municipality"], refs[str(c)]["municipality"])
    if big.sum() > 250 and name:
        r, k = np.unravel_index(int(distance_transform_edt(np.pad(big, 1)).argmax()), (big.shape[0] + 2, big.shape[1] + 2))
        x, y = g.rowcol_to_xy(np.array(r - 1), np.array(k - 1))
        ax.text(float(x), float(y), name, ha="center", va="center", fontsize=12.5, style="italic", color=INK, path_effects=halo)
for town, lon, lat in TOWNS:
    x, y = map(float, wgs84_to_utm30n(lon, lat))
    ax.plot(x, y, "s", ms=6, color=INK)
    ax.annotate(town, (x, y), (7, 6), textcoords="offset points", fontsize=12.5, weight="bold", color=INK, path_effects=halo)
ax.set(xlim=ext[:2], ylim=ext[2:], xticks=[], yticks=[])
ax.plot([g.min_x + 600, g.min_x + 2600], [g.min_y + 500] * 2, color=INK, lw=3)
ax.text(g.min_x + 1600, g.min_y + 700, "2 km", ha="center", fontsize=11, color=INK, path_effects=halo)
fig.text(0.03, 0.965, "Pinares de Burgos: quién da el permiso", fontsize=19, weight="bold", color=INK)
fig.text(0.03, 0.94, "En cursiva, el nombre del coto. El permiso de uno no vale en los demás.", fontsize=12.5, color=SOFT)
fig.legend(handles=[Patch(facecolor=PERMIT, alpha=0.62, label="Con permiso"), Patch(facecolor=FREE, alpha=0.62, label="Sin coto: hasta 3 kg al día"),
                    Patch(facecolor=DOUBT, alpha=0.8, label="Sin confirmar")], loc="lower left", bbox_to_anchor=(0.025, 0.03), ncol=3, frameon=False, fontsize=12)
fig.text(0.03, 0.015, "Cotos: Junta de Castilla y León y Micocyl. Montes y bosque: Ministerio. Relieve: IGN. 31-12-2026.", fontsize=9, color=SOFT)
fig.savefig(ROOT / "docs/knowledge/expansion/img/burgos_permisos.png", dpi=130)

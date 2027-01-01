"""El mapa de ALBARRACIN.md: la nota normal de Boletus edulis a finales de octubre y los montes del permiso. No se dibuja ninguna cita."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from scipy.ndimage import uniform_filter

RAIZ = Path(__file__).resolve().parents[3]; sys.path[:0] = [str(RAIZ / "src")]
from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.engine import BoletusEngine

Z = "teruel_albarracin"
e = BoletusEngine(pilot_dir=DATA_DIR / "zones" / Z, cfg=load_zones_config(include_hidden=True)[Z]); g = e.grid
nota = 100 * uniform_filter(np.nan_to_num(e.evaluate(species="edulis", target_date="2027-10-20", scenario="climatology", use_live_weather=False)["final_suitability"]), 3)
bosque = e.static["host_id"] > .5; coto = np.rint(e.static["legal_ref"]) == 601
verdes = LinearSegmentedColormap.from_list("v", ["#eef3ea", "#a9cf9f", "#4f9a55", "#1d5a2c"])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13})
f, a = plt.subplots(figsize=(10.5, 9.6), dpi=150)
ext = (0, g.width * g.resolution_m / 1e3, 0, g.height * g.resolution_m / 1e3)
m = a.imshow(np.where(bosque, nota, np.nan), cmap=verdes, vmin=0, vmax=70, extent=ext, interpolation="nearest"); a.set_facecolor("#fbfaf7")
a.contour(np.flipud(coto.astype(float)), [.5], colors="#8a3b12", linewidths=1.4, extent=ext)
for n, lo, la in (("Orihuela del Tremedal", -1.650, 40.550), ("Bronchales", -1.588, 40.508), ("Noguera", -1.597, 40.458), ("Griegos", -1.706, 40.426),
                  ("Guadalaviar", -1.720, 40.388), ("Tramacastilla", -1.574, 40.431), ("Pozondón", -1.470, 40.568)):
    x, y = (float(v) for v in wgs84_to_utm30n(lo, la)); x, y = (x - g.min_x) / 1e3, (y - g.min_y) / 1e3
    a.plot(x, y, "o", ms=6, color="#222", mec="white", mew=1.2)
    a.annotate(n, (x, y), xytext=(6, 6), textcoords="offset points", ha="left", color="#222", fontsize=13, bbox=dict(fc="white", ec="none", alpha=.78, pad=1.5))
a.set_xticks([]); a.set_yticks([]); [s.set_visible(False) for s in a.spines.values()]
a.plot([1.5, 6.5], [1.2, 1.2], color="#222", lw=3, solid_capstyle="butt"); a.text(4, 1.6, "5 km", ha="center")
a.set_title("Boletus edulis en la Sierra de Albarracín, a finales de octubre", loc="left", fontsize=16, pad=12)
b = f.colorbar(m, ax=a, shrink=.55, pad=.02); b.set_label("Puntos del terreno y el tiempo normal (0 a 100)"); b.outline.set_visible(False)
a.legend(handles=[Line2D([], [], color="#8a3b12", lw=2, label="Montes del permiso")], loc="lower right", frameon=True, facecolor="white", edgecolor="none")
f.savefig(RAIZ / "docs/knowledge/expansion/img/albarracin.png", bbox_inches="tight", facecolor="white")

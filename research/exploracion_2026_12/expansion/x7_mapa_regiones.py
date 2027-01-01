"""El mapa de OTRAS_REGIONES.md: dónde estamos, qué va primero y cuántas citas hay en cada comarca."""
import csv, json, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

RAIZ = Path(__file__).resolve().parents[3]
REPO = RAIZ / "data" / "repositorio"
CACHE = RAIZ / "data" / "raw" / "repositorio" / "ccaa_mapa.json"
ORDEN = {"1": ("ultzama", "erro", "cameros"), "2": ("albarracin", "gredos_norte", "tietar", "irati", "roncal")}
TONO = {"app": "#8F8A7E", "1": "#C96442", "2": "#2A7AB0", "3": "#FFFFFF"}
NOMBRE = {"app": "Ya en la app", "1": "Primero, para el otoño de 2027", "2": "Después", "3": "Más adelante, o sin decidir"}
ROTULO = {"ultzama": ("Ultzama", -.05, .36, "center"), "erro": ("Erro", .05, -.36, "center"), "cameros": ("Cameros", .25, .1, "left"), "albarracin": ("Albarracín", 0, -.3, "center"),
          "tietar": ("Gredos norte y Tiétar", 0, -.3, "center"), "roncal": ("Irati y Roncal", .2, .14, "left"), "ripolles": ("Berguedà y Ripollès", .32, -.04, "left"),
          "moncayo": ("Moncayo", .3, -.02, "left"), "gorbeia": ("Gorbeia", -.25, .1, "right"), "alto_guadarrama": ("Guadarrama", -.33, .08, "right"),
          "montseny": ("Montseny", .24, -.05, "left"), "burgos_pinares": ("Urbión y Burgos", -.15, 0, "right"), "aracena": ("Aracena", .22, 0, "left")}

if not CACHE.exists():
    r = requests.get("https://iepnb.gob.es/geoserver/ows", timeout=120, params=dict(
        service="WFS", version="2.0.0", request="GetFeature", typeNames="cartografia_base:ccaa", outputFormat="application/json", srsName="EPSG:4326"))
    r.raise_for_status()
    CACHE.write_bytes(r.content)
plt.rcParams.update({"font.family": "Inter", "font.size": 10})
fig, ax = plt.subplots(figsize=(10, 6.3), dpi=170)
from shapely.geometry import shape
for f in json.loads(CACHE.read_text())["features"]:
    g = shape(f["geometry"]).simplify(.012)
    for p in getattr(g, "geoms", [g]):
        if p.area > .002:
            ax.fill(*p.exterior.xy, facecolor="#F3F0E8", edgecolor="#CFC9BA", lw=.7, zorder=1)
por = json.loads((REPO / "citas" / "resumen.json").read_text())["por_comarca"]
quien = {c: k for k, cs in ORDEN.items() for c in cs}
filas = sorted(csv.DictReader((REPO / "comarcas.csv").open(encoding="utf-8")), key=lambda c: -por[c["comarca"]]["boletus"] - por[c["comarca"]]["niscalo"])
for c in filas:
    k = "app" if c["en_la_app"] == "1" else quien.get(c["comarca"], "3")
    n = por[c["comarca"]]["boletus"] + por[c["comarca"]]["niscalo"]
    ax.scatter(float(c["lon"]), float(c["lat"]), s=26 + 3.3 * n, color=TONO[k], edgecolor="#FFFFFF" if k != "3" else "#5F5C55", lw=1.1, zorder=3 if k == "3" else 4, alpha=.93)
    if c["comarca"] in ROTULO:
        t, dx, dy, ha = ROTULO[c["comarca"]]
        ax.text(float(c["lon"]) + dx, float(c["lat"]) + dy, t, ha=ha, va="center", fontsize=10.5, fontweight=600 if k in "12" else 400, color="#191918", zorder=6)
for k in ("1", "2", "3", "app"):
    ax.scatter([], [], s=90, color=TONO[k], edgecolor="#5F5C55" if k == "3" else "#FFFFFF", lw=1.1, label=NOMBRE[k])
uno = ax.legend(loc="lower right", bbox_to_anchor=(1.0, .02), frameon=False, fontsize=10.5, handletextpad=.4, labelspacing=.7)
ax.add_artist(uno)
talla = [ax.scatter([], [], s=26 + 3.3 * n, color="#DAD5C8", edgecolor="#8F8A7E", lw=.8, label=f"{n}") for n in (20, 100, 240)]
ax.legend(handles=talla, loc="lower right", bbox_to_anchor=(.985, .27), frameon=False, fontsize=10, ncol=3, columnspacing=1.6, handletextpad=.9, title="Citas de boletus y níscalo", title_fontsize=10)
ax.set_xlim(-9.5, 4.5); ax.set_ylim(36.7, 43.95); ax.set_aspect(1.31); ax.axis("off")
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "docs/knowledge/expansion/img/otras_regiones.png", bbox_inches="tight", pad_inches=.08, facecolor="#FFFFFF")

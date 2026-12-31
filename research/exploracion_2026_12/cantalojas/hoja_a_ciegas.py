"""Hoja para quien conozca Cantalojas-Galve: 12 parajes, 6 buenos y 6 flojos según el mapa (3 en caliza), en orden al azar y sin decir cuáles.

Genera la hoja (sin colores del modelo), las respuestas y el mapa coloreado, que se enseña después.
Criterio escrito antes de preguntar: el mapa sirve si la persona coincide en 10 de 12 o más (por azar pasa un 2 % de las veces).
Uso:  PYTHONPATH=src python3 research/exploracion_2026_12/cantalojas/hoja_a_ciegas.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib.collections import LineCollection
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, uniform_filter

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.engine import BoletusEngine

ZONE = "cantalojas_galve"
DATES = ("2027-09-25", "2027-10-10", "2027-10-25", "2027-11-08")
OUT = Path(__file__).resolve().parents[3] / "docs/knowledge/expansion"
TOWNS = (
    ("Cantalojas", -3.2465, 41.2347),
    ("Galve de Sorbe", -3.1833, 41.2238),
    ("Condemios de Arriba", -3.1254, 41.2161),
    ("Condemios de Abajo", -3.1075, 41.2191),
    ("Campisábalos", -3.1454, 41.2673),
    ("Somolinos", -3.0578, 41.2452),
    ("Albendiego", -3.0519, 41.2269),
    ("Valdepinillos", -3.1806, 41.1677),
    ("La Huerce", -3.17, 41.1525),
    ("Aldeanueva de Atienza", -3.0961, 41.1671),
)
INK, SOFT = "#1d2320", "#5b645f"

eng = BoletusEngine(pilot_dir=DATA_DIR / "zones" / ZONE, cfg=load_zones_config()[ZONE])
g, st = eng.grid, eng.static
season = np.max([np.mean([eng.evaluate(species=s, target_date=d, scenario="climatology", use_live_weather=False)["final_suitability"]
                          for d in DATES], axis=0) for s in ("edulis", "pinophilus")], axis=0)
wood = st["host_id"] > 0.5
burnt = st["fire_year"] > 0
trees = np.isin(np.rint(st["host_id"]), (1, 2))  # pinar y melojar: lo flojo también tiene que ser bosque de boletus

# --- parajes con nombre: media de 500 m alrededor, bosque sin quemar y a menos de 75 min andando
size = 11
share = uniform_filter((trees & ~burnt).astype(float), size)
cut = np.quantile(season[wood & ~burnt], (0.4, 0.8))
third = np.quantile(season[trees & ~burnt & (st["soil_ph"] < 6.0)], (1 / 3, 2 / 3))  # tercios del pinar y melojar en suelo ácido
best, worst = (uniform_filter((trees & m).astype(float), size) / np.maximum(uniform_filter(trees.astype(float), size), 1e-6)
               for m in (season >= third[1], season < third[0]))
no_fire = uniform_filter(burnt.astype(float), 2 * size + 1) < 1e-6
mean = uniform_filter(season * trees, size) / np.maximum(uniform_filter(trees.astype(float), size), 1e-6)
places = [p for p in json.loads((CONFIG_DIR / "places_added.json").read_text(encoding="utf-8"))["lugares"] if p["k"] == "paraje" and p["z"] == ZONE]
cand = []
for p in places:
    x, y = wgs84_to_utm30n(p["lon"], p["lat"])
    r, c = (int(round(float(v))) for v in g.xy_to_rowcol(x, y))
    if 12 <= r < g.height - 12 and 12 <= c < g.width - 12 and share[r, c] >= 0.7 and no_fire[r, c] and st["walk_min"][r, c] <= 75:
        cand.append((float(mean[r, c]), p["n"], p["m"], float(x), float(y), float(np.median(st["soil_ph"][r - 5 : r + 6, c - 5 : c + 6])),
                     float(best[r, c]), float(worst[r, c])))
rng = np.random.default_rng(20261231)
acid = [v for v in cand if v[5] < 6.0]
lime = [v for v in cand if v[5] > 7.0]
picked: list = []
# Claros: al menos la mitad de lo que hay alrededor es del tercio mejor (o del más flojo).
# Los flojos, mitad en caliza (donde el mapa da casi cero) y mitad en suelo ácido, que es lo difícil de acertar
# (primero estos: hay pocos)
for kind, want, pool in (("floja, suelo ácido", 3, [v for v in acid if v[7] >= 0.5]), ("floja, caliza", 3, lime),
                         ("buena", 6, [v for v in acid if v[6] >= 0.5])):
    n = 0
    for i in rng.permutation(len(pool)):
        v = pool[i]
        if n < want and all(np.hypot(v[3] - q[1][3], v[4] - q[1][4]) >= 1200 for q in picked):
            picked.append((kind, v))
            n += 1
    assert n == want, (kind, n, len(pool))
picked = [picked[i] for i in rng.permutation(12)]

# --- dibujo
ext = (g.min_x, g.max_x, g.min_y, g.max_y)
gy, gx = np.gradient(gaussian_filter(st["dem"].astype(float), 0.7), g.resolution_m)
shade = np.clip(0.80 + 0.55 * (gx * 0.7 + -gy * 0.7), 0.35, 1.0)
roads = json.loads((DATA_DIR / "raw/added" / f"{ZONE}_viales.json").read_text(encoding="utf-8"))
halo = [pe.withStroke(linewidth=3, foreground="white")]
RAMP = ("#e6efe4", "#9fcf9f", "#2f8f4e")  # un solo tono, de claro a oscuro


def base(title: str, sub: str, extra: float = 0.0):
    """`extra`: pulgadas de más abajo, para la lista de parajes."""
    h = 9.4 + extra
    fig = plt.figure(figsize=(11.7, h), facecolor="white")
    ax = fig.add_axes((0.025, (0.105 * 9.4 + extra) / h, 0.95, 0.80 * 9.4 / h))
    ax.imshow(shade, cmap="gray", vmin=0, vmax=1, extent=ext, alpha=0.55)
    fig.text(0.03, 1 - 0.423 / h, title, fontsize=19, weight="bold", color=INK)
    fig.text(0.03, 1 - 0.733 / h, sub, fontsize=12.5, color=SOFT)
    return fig, ax


def finish(fig, ax, handles, name: str):
    lines = [np.array(p) for k, parts in roads["lines"].items() if roads["form"].get(k) == "singleCarriageway" for p in parts]
    ax.add_collection(LineCollection(lines, colors="white", linewidths=2.6, zorder=3))
    ax.add_collection(LineCollection(lines, colors="#8a6d3b", linewidths=1.2, zorder=4))
    for town, lon, lat in TOWNS:
        x, y = map(float, wgs84_to_utm30n(lon, lat))
        if g.min_x < x < g.max_x and g.min_y < y < g.max_y:
            ax.plot(x, y, "s", ms=6, color=INK, zorder=6)
            right = x > g.max_x - 3200
            ax.annotate(town, (x, y), {"Condemios de Arriba": (-14, -19), "Condemios de Abajo": (8, 8)}.get(town, (-7 if right else 7, 5)), textcoords="offset points", ha="right" if right else "left", fontsize=12,
                        weight="bold", color=INK, path_effects=halo, zorder=7)
    ax.set(xlim=ext[:2], ylim=ext[2:], xticks=[], yticks=[])
    ax.plot([g.min_x + 700, g.min_x + 2700], [g.min_y + 500] * 2, color=INK, lw=3, zorder=8)
    ax.text(g.min_x + 1700, g.min_y + 650, "2 km", ha="center", fontsize=11, color=INK, path_effects=halo, zorder=8)
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.025, ax.get_position().y0 - 0.56 / fig.get_figheight()), ncol=5, frameon=False, fontsize=11, columnspacing=1.3, handletextpad=0.5)
    fig.text(0.03, 0.02, "Relieve, carreteras y nombres: IGN. Bosque: Mapa Forestal de España. Incendio: EFFIS y Sentinel-2. Roca: IGME.", fontsize=9, color=SOFT)
    fig.savefig(OUT / "img" / name, dpi=150)
    plt.close(fig)


def fire(ax):
    ax.contourf(burnt.astype(float), levels=[0.5, 1.5], colors="none", hatches=["////"], extent=ext, origin="upper", zorder=2)
    ax.contour(burnt.astype(float), levels=[0.5], colors=SOFT, linewidths=0.8, extent=ext, origin="upper", zorder=2)


road = Line2D([], [], color="#8a6d3b", lw=1.6, label="Carretera o calle")
fire_key = Patch(facecolor="white", edgecolor=SOFT, hatch="////", label="Quemado en 2025-2026")

fig, ax = base("¿Dónde saldrían boletus aquí?", "Para cada número: ¿es buena zona de boletus en otoño, floja, o no la conoces? No hace falta decir dónde están tus setales.", 1.5)
for i, (_, v) in enumerate(picked):
    fig.text(0.03 + 0.32 * (i // 4), 0.155 - 0.031 * (i % 4), f"{i + 1}. {v[1]}", fontsize=12.5, color=INK)
ax.imshow(np.ma.masked_where(~wood, wood), cmap=ListedColormap(["#a9c4a4"]), extent=ext, alpha=0.6)
fire(ax)
for i, (_, v) in enumerate(picked, 1):
    ax.plot(v[3], v[4], "o", ms=23, mfc="white", mec=INK, mew=2, zorder=9)
    ax.text(v[3], v[4], str(i), ha="center", va="center_baseline", fontsize=13, weight="bold", color=INK, zorder=10)
finish(fig, ax, [Patch(facecolor="#a9c4a4", label="Bosque"), fire_key, road], "cantalojas_hoja_a_ciegas.png")

fig, ax = base("Lo que dice el mapa de Boletaria", "Boletus (edulis y pinophilus), media de finales de septiembre a principios de noviembre en un año normal")
cls = np.digitize(season, cut)
ax.imshow(np.ma.masked_where(~wood | burnt, cls), cmap=ListedColormap(RAMP), vmin=0, vmax=2, extent=ext, alpha=0.9)
fire(ax)
code = np.rint(st["legal_ref"])
for ref in range(301, 307):
    ax.contour((code == ref).astype(float), levels=[0.5], colors=INK, linewidths=1.5, extent=ext, origin="upper", zorder=5)
finish(fig, ax, [Patch(facecolor=RAMP[2], label="Lo mejor (20 %)"), Patch(facecolor=RAMP[1], label="Intermedio (40 %)"),
                 Patch(facecolor=RAMP[0], edgecolor=SOFT, lw=0.5, label="Lo más flojo (40 %)"), fire_key,
                 Line2D([], [], color=INK, lw=1.8, label="Monte con permiso")], "cantalojas_mapa.png")

key = [{"n": i, "paraje": v[1], "municipio": v[2], "mapa": kind, "valor": round(100 * v[0])} for i, (kind, v) in enumerate(picked, 1)]
(DATA_DIR / "validation" / "cantalojas_hoja_a_ciegas.json").write_text(json.dumps({
    "criterio": "10 de 12 coincidencias o más; por azar pasa el 1,9 % de las veces", "fechas": DATES, "parajes": key}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
for k in key:
    print(k)
print(len(acid), "parajes en suelo ácido y", len(lime), "en caliza")

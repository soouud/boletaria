#!/usr/bin/env python3
"""Genera `fire.npz`: bosque quemado desde 2025 en cada comarca. No toca layers.npz.

El mapa forestal es anterior a estos incendios y sigue viendo árboles donde ya no los hay. Se cruza:
  1. Perímetros de EFFIS (Copernicus), que dicen dónde y cuándo ardió, pero incluyen islas sin quemar.
  2. Sentinel-2 antes y después: caída del índice NBR (dNBR), corregida con el bosque no quemado de alrededor.

Un píxel cuenta como quemado con dNBR >= 0,10 dentro del perímetro, o >= 0,27 a menos de 500 m de él. Las islas
verdes de menos de unos 300 m se dan por quemadas: están rodeadas de árboles que pueden caer. Donde consta
como quemado, `load_raster_stack` quita el árbol huésped y el modelo da idoneidad 0.

Al cabo de unos años habrá que revisarlo: robles y castaños rebrotan; el pinar tarda décadas.

Uso:  pip install rasterio requests && PYTHONPATH=src python3 scripts/build_fire_layers.py
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
import os
import re
import warnings

import numpy as np
import requests
from scipy.ndimage import binary_closing, binary_opening, distance_transform_edt

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.vector_ingest import rasterize_geojson_polygons

EFFIS = ("https://maps.effis.emergency.copernicus.eu/effis?service=WFS&version=1.1.0&request=GetFeature"
         "&typeName=ms:modis.ba.poly&outputFormat=geojson&bbox={},{},{},{}")
S3 = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/"
TILES = {  # tesela Sentinel-2 que cubre cada comarca
    "guadarrama_lozoya": "30/T/VL", "alto_guadarrama": "30/T/VL", "sierra_rincon": "30/T/VL", "segovia_montes": "30/T/VL",
    "sierra_oeste": "30/T/UK", "avila_gredos": "30/T/UK", "soria_pinar_grande": "30/T/WM", "soria_urbion": "30/T/WM",
    "cantalojas_galve": "30/T/VL", "burgos_pinares": "30/T/VM", "rioja_cameros": "30/T/WM",
    "navarra_ultzama": "30/T/XN", "navarra_erro": "30/T/XN", "teruel_albarracin": "30/T/XK",
}
SINCE = "2025-01-01"
MIN_HA = 15.0
BURNT_DNBR = 0.10
MAX_FALSE_ALARM = 2.5  # % de bosque sano que parece quemado: en los hayedos, la hoja nueva de primavera
EDGE_DNBR = 0.27  # fuera del perímetro: por debajo puede ser solo la caída natural de la hoja
CLEAR = (4, 5, 6, 7, 11)  # clases SCL sin nubes ni sombras


def scenes(tile: str, start: date, end: date, n: int) -> list:
    """Las `n` escenas menos nubosas entre dos fechas."""
    ids, month = set(), start.replace(day=1)
    while month <= end:
        url = f"{S3}?list-type=2&delimiter=/&prefix=sentinel-s2-l2a-cogs/{tile}/{month.year}/{month.month}/"
        ids |= set(re.findall(r"sentinel-s2-l2a-cogs/[^<]*/(S2[A-D]_\w+_L2A)/", requests.get(url, timeout=60).text))
        month = (month + timedelta(days=32)).replace(day=1)
    ids = [i for i in ids if start.strftime("%Y%m%d") <= i.split("_")[2] <= end.strftime("%Y%m%d")]

    def meta(i):
        d = i.split("_")[2]
        base = f"{S3}sentinel-s2-l2a-cogs/{tile}/{d[:4]}/{int(d[4:6])}/{i}/"
        try:
            p = requests.get(base + i + ".json", timeout=60).json()["properties"]
            return float(p["eo:cloud_cover"]), base, bool(p.get("earthsearch:boa_offset_applied", True))
        except Exception:
            return None

    with ThreadPoolExecutor(12) as pool:
        found = [m for m in pool.map(meta, ids) if m]
    return sorted(found)[:n]


def nbr(scene, grid) -> np.ndarray:
    """NBR = (B8A - B12) / (B8A + B12) en la malla de la comarca; NaN donde hay nube o falta dato."""
    import rasterio
    from rasterio.windows import from_bounds

    _, base, offset_applied = scene
    box = (grid.min_x, grid.min_y, grid.max_x, grid.max_y)
    shape = (int((box[3] - box[1]) / 20), int((box[2] - box[0]) / 20))

    def read(band):
        with rasterio.open("/vsicurl/" + base + band + ".tif") as src:
            return src.read(1, window=from_bounds(*box, src.transform), out_shape=shape, boundless=True, fill_value=0)

    a, b = (read(k).astype(np.float32) * 1e-4 - (0.0 if offset_applied else 0.1) for k in ("B8A", "B12"))
    ok = np.isin(read("SCL"), CLEAR) & (a + b > 0.02)
    return np.where(ok, (a - b) / np.maximum(a + b, 1e-6), np.nan)


def to_grid(img: np.ndarray, grid) -> np.ndarray:
    """Media de 9 muestras de 20 m por píxel de la comarca."""
    x, y = grid.meshgrid_xy()
    steps = np.linspace(-0.35, 0.35, 3) * grid.resolution_m
    out = []
    for dx in steps:
        for dy in steps:
            r = np.clip(((grid.max_y - (y + dy)) / 20).astype(int), 0, img.shape[0] - 1)
            c = np.clip(((x + dx - grid.min_x) / 20).astype(int), 0, img.shape[1] - 1)
            out.append(img[r, c])
    return np.nanmean(np.stack(out), axis=0)


def burnt_mask(d: np.ndarray, inside: np.ndarray, near: np.ndarray, res_m: float) -> np.ndarray:
    drop = np.nan_to_num(d, nan=0.0)
    burnt = (inside & (drop >= BURNT_DNBR)) | (near & (drop >= EDGE_DNBR))
    burnt |= inside & np.isnan(d)  # sin imagen válida: manda el perímetro
    k = max(1, int(round(150 / res_m)))
    disk = np.hypot(*np.mgrid[-k : k + 1, -k : k + 1]) <= k + 0.3
    # Se prolonga el borde para que el relleno no deje una franja sin quemar en el límite de la comarca
    wide = np.pad(burnt, k + 2, mode="edge")
    wide = binary_opening(binary_closing(wide, disk), np.ones((2, 2), bool))
    return wide[k + 2 : -k - 2, k + 2 : -k - 2] & near


def main() -> None:
    warnings.simplefilter("ignore", RuntimeWarning)
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    summary = {"generado": date.today().isoformat(), "fuentes": "EFFIS (Copernicus) y Sentinel-2 L2A", "comarcas": {}}
    for zid, cfg in load_zones_config().items():
        b = cfg.bbox_wgs84
        grid, st = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
        ha = grid.resolution_m ** 2 / 1e4
        forest = st["host_id"] > 0.5
        r = requests.get(EFFIS.format(b.min_lon, b.min_lat, b.max_lon, b.max_lat), timeout=120)
        r.raise_for_status()
        by_day = {}
        for f in r.json()["features"]:
            day = f["properties"]["FIREDATE"][:10]
            if day >= SINCE:
                by_day.setdefault(day, []).append(f)
        # Focos con pocos días de diferencia se tratan juntos: comparten las imágenes de antes y después
        events = []
        for day in sorted(by_day):
            if events and (date.fromisoformat(day) - date.fromisoformat(events[-1][0])).days <= 7:
                events[-1][1].extend(by_day[day])
            else:
                events.append((day, list(by_day[day])))
        year = np.zeros(forest.shape, np.int16)
        severity = np.zeros(forest.shape, np.float32)
        rows = []
        masks = [(d, rasterize_geojson_polygons({"type": "FeatureCollection", "features": fs}, grid, lambda p: 1.0, 0.0,
                                                coords_are_wgs84=True) > 0.5) for d, fs in events]
        any_fire = np.any([m for _, m in masks], axis=0) if masks else np.zeros_like(forest)
        for day, inside in masks:
            if inside.sum() * ha < MIN_HA:
                continue
            t0 = date.fromisoformat(day)
            pre = scenes(TILES[zid], t0 - timedelta(days=50), t0 - timedelta(days=1), 9)
            post = scenes(TILES[zid], t0 + timedelta(days=35), min(t0 + timedelta(days=75), date.today()), 6)
            with ThreadPoolExecutor(12) as pool:
                imgs = list(pool.map(lambda s: nbr(s, grid), pre + post))
            before, after = np.nanmedian(imgs[: len(pre)], axis=0), np.nanmedian(imgs[len(pre):], axis=0)
            d = to_grid(before - after, grid)
            near = distance_transform_edt(~inside) * grid.resolution_m <= 500
            control = forest & ~near & ~any_fire
            d -= np.nanmedian(d[control])
            burnt = burnt_mask(d, inside, near, grid.resolution_m)
            false_alarm = 100 * float(np.nanmean(d[control] >= 0.27))
            if false_alarm > MAX_FALSE_ALARM:  # la imagen no vale para buscar fuera del perímetro oficial
                burnt &= inside
            year[burnt] = t0.year
            severity[burnt] = np.maximum(severity, np.nan_to_num(np.clip(d, 0, 1.5), nan=BURNT_DNBR))[burnt]
            rows.append({
                "fecha": day, "perimetro_effis_ha": round(inside.sum() * ha), "quemado_ha": round(burnt.sum() * ha),
                "bosque_quemado_ha": round((burnt & forest).sum() * ha),
                "bosque_con_dano_grave_ha": round((burnt & forest & (severity >= 0.27)).sum() * ha),
                "bosque_en_perimetro_sin_quemar_ha": round((inside & ~burnt & forest).sum() * ha),
                "falsa_alarma_bosque_control_pct": round(false_alarm, 2),
                "sin_imagen_pct": round(100 * float(np.isnan(d[inside]).mean()), 1),
                "escenas": [len(pre), len(post)],
            })
        path = DATA_DIR / "zones" / zid / "fire.npz"
        if rows:
            np.savez_compressed(path, fire_year=year, fire_dnbr=np.round(severity * 1000).astype(np.int16))
        elif path.exists():
            path.unlink()
        summary["comarcas"][zid] = {
            "bosque_total_ha": round(forest.sum() * ha), "bosque_quemado_ha": round(((year > 0) & forest).sum() * ha), "incendios": rows}
        print(zid, json.dumps(summary["comarcas"][zid], ensure_ascii=False))
    (DATA_DIR / "validation" / "fire_layers.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

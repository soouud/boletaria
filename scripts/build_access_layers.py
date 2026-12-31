#!/usr/bin/env python3
"""Genera `access.npz`: minutos a pie desde la carretera o calle más cercana, en cada comarca.

Sustituye a los 10 aparcamientos escritos a mano de model/integrity.py, que en Soria medían la distancia a Montejo.
  - Dónde llega un coche: carreteras en uso y calles de la red viaria oficial (IDEM Comunidad de Madrid, IDECyL Junta
    de Castilla y León). Las pistas forestales NO cuentan: muchas están cerradas al tráfico.
  - A pie: camino más rápido sobre el relieve con la velocidad de Tobler (1993), y al 60 % fuera de carretera, pista
    o senda, como propone el mismo trabajo. No cruza embalses.
No dice si hay sitio para aparcar: ese dato no existe en abierto.

Uso:  pip install rasterio requests && PYTHONPATH=src python3 scripts/build_access_layers.py        (--refresh vuelve a descargar)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
import requests
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from boletus_madrid.config import DATA_DIR, load_regional_zones
from boletus_madrid.geo.io import load_raster_stack

RAW = DATA_DIR / "raw" / "access_oficial"
IDEM = ("https://idem.comunidad.madrid/geoidem/wfs", "BTA:IDEM_BTA_REDVIARIA_LIN_17")
IDECYL = ("https://idecyl.jcyl.es/geoserver/wfs", "viascomunicacion:carr_cyl_red_vias")
IDECYL_STREETS = ("https://idecyl.jcyl.es/geoserver/wfs", "callejero:cartociudad_cyl_tramo_vial")
WATER = ("https://idecyl.jcyl.es/geoserver/wfs", "hidrografia:hidro_cyl_masas")
OFF_PATH = 0.6
MAX_MIN = 250


def _get(name: str, source: tuple, bbox: str, refresh: bool) -> list:
    path = RAW / f"{name}.json"
    if refresh or not path.exists():
        r = requests.get(source[0], timeout=280, params=dict(
            service="WFS", version="2.0.0", request="GetFeature", typeNames=source[1], outputFormat="application/json",
            srsName="EPSG:25830", bbox=bbox))
        r.raise_for_status()
        d = r.json()
        if d.get("numberMatched") not in (None, "unknown", len(d["features"])):
            raise RuntimeError(f"{name}: descarga incompleta")
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(d), encoding="utf-8")
    return [f for f in json.loads(path.read_text(encoding="utf-8"))["features"] if f.get("geometry")]


def classify(source: str, p: dict) -> str:
    """'coche', 'pie' o '' si no sirve."""
    if source == "mad":
        kind = p["id_fenomeno"]
        if kind == "Carretera de calzada única" or kind.startswith(("Autov", "Autop", "Carretera")):
            return "" if p.get("estado") == "ABN" else "coche"
        return {"Vía urbana": "coche", "Senda": "pie", "Pista": "pie", "Vía pecuaria": "pie"}.get(kind, "")
    if source == "cyl":
        if p.get("rt_estado_") not in (None, "En servicio") or p.get("rt_acceso") not in (None, "Libre"):
            return ""
        return "pie" if p.get("rt_tipovia") == "Camino" else "coche"
    if source == "calles":
        return "pie" if p.get("tipo_v_des") in ("Camino", "Pista") or p.get("tip_via_in") == "CMNO" else "coche"
    return ""


def tobler_kmh(slope: np.ndarray) -> np.ndarray:
    return 6.0 * np.exp(-3.5 * np.abs(slope + 0.05))


def walking_minutes(dem: np.ndarray, cell: float, car: np.ndarray, path: np.ndarray, water: np.ndarray) -> np.ndarray:
    """Minutos desde la celda con coche más cercana, por el camino más rápido (8 vecinos)."""
    h, w = dem.shape
    idx = np.arange(h * w).reshape(h, w)
    rows, cols, costs = [], [], []
    on = car | path
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = (slice(0, h - dr), slice(max(0, -dc), w - max(0, dc)))
        b = (slice(dr, h), slice(max(0, dc), w - max(0, -dc)))
        dist = cell * np.hypot(dr, dc)
        rise = (dem[b] - dem[a]) / dist
        speed_up, speed_down = tobler_kmh(rise), tobler_kmh(-rise)
        factor = np.where(on[a] & on[b], 1.0, OFF_PATH)
        dry = ~(water[a] | water[b])
        length_km = np.hypot(dist, dem[b] - dem[a]) / 1000.0
        for src, dst, speed in ((a, b, speed_up), (b, a, speed_down)):
            rows.append(idx[src][dry]); cols.append(idx[dst][dry])  # noqa: E702
            costs.append((60.0 * length_km / (np.maximum(speed, 0.2) * factor))[dry])
    graph = coo_matrix((np.concatenate(costs), (np.concatenate(rows), np.concatenate(cols))), shape=(h * w, h * w)).tocsr()
    out = dijkstra(graph, indices=idx[car], min_only=True, limit=MAX_MIN)
    return out.reshape(h, w)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    refresh = ap.parse_args().refresh
    grids = {z: load_raster_stack(DATA_DIR / "zones" / z, fires=False) for z in load_regional_zones()}
    jobs = {}
    for z, (g, _) in grids.items():
        # Solo lo que cae en la comarca: junto a su borde, los minutos pueden salir algo altos
        box = f"{g.min_x},{g.min_y},{g.max_x},{g.max_y},EPSG:25830"
        for key, src in (("mad", IDEM), ("cyl", IDECYL), ("calles", IDECYL_STREETS), ("agua", WATER)):
            jobs[f"{key}_{z}"] = (src, box)
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(lambda kv: _get(kv[0], *kv[1], refresh), jobs.items())))

    report = {}
    for z, (g, st) in grids.items():
        shape, tr = (g.height, g.width), from_origin(g.min_x, g.max_y, g.resolution_m, g.resolution_m)

        def burn(shapes: list, all_touched: bool = True) -> np.ndarray:
            if not shapes:
                return np.zeros(shape, bool)
            return rasterize(
                [(s, 1) for s in shapes], out_shape=shape, transform=tr, all_touched=all_touched, dtype=np.uint8
            ).astype(bool)

        kinds: dict = {"coche": [], "pie": []}
        for src in ("mad", "cyl", "calles"):
            for f in got[f"{src}_{z}"]:
                k = classify(src, f["properties"])
                if k:
                    kinds[k].append(f["geometry"])
        # Polygon water masks use all_touched=False and never block forested shoreline pixels
        water = burn(
            [f["geometry"] for f in got[f"agua_{z}"] if f["properties"].get("fenomeno") in ("EMBALSE", "LAGUNA", "LAGO")],
            all_touched=False,
        )
        car, path = burn(kinds["coche"], all_touched=True), burn(kinds["pie"], all_touched=True)
        water &= ~(car | path | (st["host_id"] > 0.5))
        minutes = walking_minutes(st["dem"].astype(float), g.resolution_m, car, path, water)
        np.savez_compressed(DATA_DIR / "zones" / z / "access.npz",
                            walk_min=np.where(np.isfinite(minutes), np.minimum(np.rint(minutes), MAX_MIN), 255).astype(np.uint8))
        wood = st["host_id"] > 0.5
        v = np.where(np.isfinite(minutes), minutes, MAX_MIN)[wood]
        report[z] = dict(tramos_coche=len(kinds["coche"]), tramos_pie=len(kinds["pie"]), mediana_min=round(float(np.median(v)), 1),
                         bosque_a_menos_de_15_min_pct=round(100 * float((v < 15).mean()), 1),
                         bosque_a_mas_de_60_min_pct=round(100 * float((v > 60).mean()), 1))
        print(z, report[z])
    (DATA_DIR / "validation" / "access_layers.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

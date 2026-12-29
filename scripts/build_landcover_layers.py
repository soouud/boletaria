#!/usr/bin/env python3
"""Genera `landcover.npz` (`open_habitat_id` uint8) para especies de pastizal abierto (Seta de cardo / Pleurotus eryngii).

Usa cartografía oficial sin tocar `host_id` ni `forest.npz`:
  1. MITECO Foto Fija del Mapa Forestal de España (`foto_fija_mfe:ff_uso`, 1:25.000, cobertura nacional)
     para separar pastizales secos, pastizal-matorral/erial, dehesas abiertas (FCC < 35 %) y prados frescos
     de núcleos urbanos (`id_claifn=300`), aguas (`500`), cultivos/regadío (`200`), roquedos (`151`) y bosque cerrado.
  2. Enriquecimiento local dentro de la Comunidad de Madrid con IDEM Mapa de Terreno Forestal (`idem_forest/*_mtforest.geojson`)
     cuando está presente en `data/raw/idem_forest/`.
  3. Exclusión estricta final sobre agua (`soil_ph == 6.80 & soil_sand_pct < 1`), urbano (`id_claifn == 300`),
     bosque cerrado (`fcc_pct >= 35`), y bosque quemado reciente (`fire_year > 0`, reforzado además en `load_raster_stack`).

Clases de `open_habitat_id` (`uint8`):
  0 = no_apto (urbano, agua, carreteras/artificial, regadío, roquedo, bosque cerrado, bosque quemado)
  1 = pastizal_seco (Pastizal seco / herbazal — óptimo Eryngium campestre)
  2 = pastizal_matorral_erial (Pastizal-matorral / erial / barbecho abierto)
  3 = dehesa_abierta (Dehesa o arbolado claro FCC < 35 %)
  4 = prado_fresco (Prado fresco / pastizal subalpino)

Uso:  PYTHONPATH=src python3 scripts/build_landcover_layers.py        (--refresh vuelve a descargar)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import GridSpec, load_raster_stack
from boletus_madrid.geo.pilot_data import OPEN_HABITAT_CODES
from boletus_madrid.geo.vector_ingest import (
    map_idem_mtforest_to_open_habitat,
    map_mfe_ff_uso_to_open_habitat,
    rasterize_geojson_polygons,
)

RAW = DATA_DIR / "raw" / "landcover_oficial"
MFE_WFS = "https://iepnb.gob.es/geoserver/foto_fija_mfe/ows"
MFE_USO_LAYER = "foto_fija_mfe:ff_uso"
MFE_PROPS = "geom,id_claifn,nb_claifin,nb_tipestr,descr_clamfe,nb_forher,nb_format,nb_format2,nm_fccarb,id_sp1,nb_lulucf_nivel1"
MADRID_ZONES = ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "sierra_oeste")

# Known urban centers and reservoirs inside our 8 zones that MUST always evaluate to open_habitat_id == 0
SANITY_ZERO_POINTS: List[Tuple[str, str, float, float]] = [
    ("guadarrama_lozoya", "Rascafría (casco urbano)", -3.8805, 40.9045),
    ("guadarrama_lozoya", "Embalse de Pinilla", -3.8050, 40.9225),
    ("sierra_oeste", "San Martín de Valdeiglesias (urbano)", -4.3985, 40.3620),
    ("sierra_oeste", "Embalse de San Juan", -4.3260, 40.3665),
    ("soria_pinar_grande", "Embalse de la Cuerda del Pozo", -2.7900, 41.8680),
    ("soria_pinar_grande", "Abejar (urbano)", -2.7850, 41.8090),
    ("soria_urbion", "Covaleda (urbano)", -2.8820, 41.9360),
    ("segovia_montes", "La Granja de San Ildefonso (urbano)", -4.0060, 40.9010),
    ("avila_gredos", "Embalse de El Burguillo", -4.5450, 40.4250),
    ("avila_gredos", "Navaluenga (urbano)", -4.7075, 40.4118),
    ("avila_gredos", "Monte 60 Valle de Iruelas (quemado 2026)", -4.6000, 40.3800),
]


def _fetch_wfs_paged(url: str, params: Dict[str, Any], name: str, page_size: int = 2000) -> Dict[str, Any]:
    """Fetch all features from GeoServer WFS 2.0.0 using paging so large boxes never truncate."""
    features: List[Dict[str, Any]] = []
    start = 0
    while True:
        q = dict(params, count=page_size, startIndex=start)
        r = requests.get(url, params=q, timeout=180)
        r.raise_for_status()
        data = r.json()
        batch = data.get("features") or []
        features.extend(batch)
        matched = data.get("numberMatched")
        if len(batch) < page_size:
            break
        if isinstance(matched, int) and len(features) >= matched:
            break
        start += len(batch)
    return {"type": "FeatureCollection", "features": features}


def _cached_mfe_uso(zid: str, grid: GridSpec, refresh: bool) -> Dict[str, Any]:
    path = RAW / f"ff_uso_{zid}.json"
    if not refresh and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    box = f"{grid.min_x},{grid.min_y},{grid.max_x},{grid.max_y}"
    # Fetch only candidate open/low-canopy polygons; MFE ff_uso is a clean topological partition of Spain,
    # so omitting Artificial (300), Water (500), Agriculture (200), Wetland (143), Bare rock (151/152) and
    # closed forest (111 with FCC >= 35) leaves all those pixels strictly 0 without downloading multi-province urban polygons.
    cql = (
        f"BBOX(geom,{box},'EPSG:25830') AND "
        "(id_claifn IN (121,141,142,171) OR (id_claifn=111 AND nm_fccarb<35))"
    )
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": MFE_USO_LAYER,
        "outputFormat": "application/json",
        "srsName": "EPSG:25830",
        "propertyName": MFE_PROPS,
        "cql_filter": cql,
    }
    data = _fetch_wfs_paged(MFE_WFS, params, f"ff_uso_{zid}")
    RAW.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def _burn(gj: Dict[str, Any], grid: GridSpec, fn: Callable[[Dict[str, Any]], Optional[float]], default: float = 0.0) -> np.ndarray:
    try:
        from rasterio.features import rasterize
        from rasterio.transform import from_origin

        shapes = []
        for feat in gj.get("features") or []:
            geom = feat.get("geometry")
            if not geom:
                continue
            val = fn(feat.get("properties") or {})
            if val is None:
                continue
            shapes.append((geom, float(val)))
        if not shapes:
            return np.full((grid.height, grid.width), default, dtype=np.float32)
        where = from_origin(grid.min_x, grid.max_y, grid.resolution_m, grid.resolution_m)
        return rasterize(shapes, out_shape=(grid.height, grid.width), transform=where, fill=default, dtype="float32")
    except ImportError:
        return rasterize_geojson_polygons(gj, grid, fn, default_value=default, coords_are_wgs84=False)


def build_zone_landcover(zid: str, zdir: Path, mfe_gj: Dict[str, Any]) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Build `open_habitat_id` uint8 array and per-zone stats dict for one zone."""
    grid, st_nf = load_raster_stack(zdir, fires=False)
    _, st_f = load_raster_stack(zdir, fires=True)
    ha = (grid.resolution_m ** 2) / 1e4

    # 1. Base open habitat from nationwide MITECO foto_fija_mfe:ff_uso (partition: skip 0 polygons for speed)
    def _mfe_val(p: Dict[str, Any]) -> Optional[float]:
        v = map_mfe_ff_uso_to_open_habitat(p)
        return float(v) if v > 0 else None

    open_arr = np.rint(_burn(mfe_gj, grid, _mfe_val, 0.0)).astype(np.uint8)

    # 2. Enrich Madrid interior with local IDEM Mapa de Terreno Forestal (LiDAR FCC + DS_CLAIFN/DS_FORHER)
    idem_used = False
    idem_path = DATA_DIR / "raw" / "idem_forest" / f"{zid}_mtforest.geojson"
    if zid in MADRID_ZONES and idem_path.exists():
        idem_gj = json.loads(idem_path.read_text(encoding="utf-8"))
        # Burn single pass: -1 sentinel outside IDEM polygons, 0..4 inside IDEM polygons
        idem_raw = _burn(idem_gj, grid, lambda p: float(map_idem_mtforest_to_open_habitat(p)), -1.0)
        in_mad = (st_nf.get("forest_official", np.zeros_like(st_nf["dem"])) == 0) & (idem_raw >= -0.5)
        open_arr = np.where(in_mad, np.rint(np.clip(idem_raw, 0.0, 4.0)), open_arr).astype(np.uint8)
        idem_used = True

    # 3. Strict hard exclusions (always override to 0):
    #    a) Any explicit Artificial/Water/Wetland/Bare rock polygons if present in cached MFE
    hard_excl = _burn(
        mfe_gj,
        grid,
        lambda p: 1.0 if int(round(float(p.get("id_claifn") or 0))) in (300, 500, 143, 151, 152) else None,
        0.0,
    ) > 0.5
    #    b) Water from lithology (soil_ph == 6.80 & soil_sand_pct < 1)
    water_litho = (np.abs(st_nf["soil_ph"] - 6.80) < 0.02) & (st_nf["soil_sand_pct"] < 1.0)
    #    c) Closed canopy forest (FCC >= 35%) or dense pine/beech/cistus stands
    dense_canopy = st_nf["fcc_pct"] >= 35.0
    non_dehesa_wood = np.isin(np.rint(st_nf["host_id"]).astype(int), [1, 4, 6])
    #    d) Recent wildfires (2025-2026) — also enforced dynamically in geo/io.py load_raster_stack
    burnt = st_f.get("fire_year", np.zeros_like(st_nf["dem"])) > 0

    open_arr[hard_excl | water_litho | dense_canopy | non_dehesa_wood] = 0
    # Store unburned open_habitat_id in landcover.npz? No: keep pre-fire in landcover.npz so BOLETARIA_IGNORE_FIRES=1
    # works symmetrically with forest.npz, while load_raster_stack(fires=True) zeroes burnt pixels dynamically!
    # Wait: report both pre-fire and active (post-fire) stats in landcover_layers.json.
    open_active = np.where(burnt, 0, open_arr).astype(np.uint8)

    np.savez_compressed(zdir / "landcover.npz", open_habitat_id=open_arr)

    counts_ha = {
        f"{k}_{OPEN_HABITAT_CODES[k]}": round(float((open_active == k).sum()) * ha, 1)
        for k in sorted(OPEN_HABITAT_CODES)
    }
    open_total_ha = round(float((open_active > 0).sum()) * ha, 1)
    calc_open_ha = round(float(((open_active > 0) & (st_nf["soil_ph"] >= 7.0)).sum()) * ha, 1)
    burnt_zeroed_ha = round(float(((open_arr > 0) & burnt).sum()) * ha, 1)

    stats = {
        "area_total_ha": round(float(open_arr.size) * ha, 1),
        "open_habitat_total_ha": open_total_ha,
        "open_habitat_pct": round(100.0 * float((open_active > 0).mean()), 1),
        "open_calizo_ha": calc_open_ha,
        "quemado_anulado_ha": burnt_zeroed_ha,
        "clases_ha": counts_ha,
        "fuente_idem_madrid": idem_used,
        "mfe_features": len(mfe_gj.get("features") or []),
    }
    return open_active, stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Volver a descargar WFS de MITECO")
    args = parser.parse_args()

    zones_cfg = load_zones_config()
    grids = {z: load_raster_stack(DATA_DIR / "zones" / z, fires=False)[0] for z in zones_cfg}

    print(f"Downloading / loading {MFE_USO_LAYER} for {len(zones_cfg)} zones...")
    with ThreadPoolExecutor(4) as pool:
        fetched = dict(
            zip(
                zones_cfg.keys(),
                pool.map(lambda z: _cached_mfe_uso(z, grids[z], args.refresh), zones_cfg.keys()),
            )
        )

    report: Dict[str, Any] = {
        "generado": date.today().isoformat(),
        "fuentes": f"MITECO MFE {MFE_USO_LAYER} (1:25.000); IDEM Mapa de Terreno Forestal (Madrid)",
        "clases": OPEN_HABITAT_CODES,
        "comarcas": {},
        "sanity_checks_cero": [],
    }

    for zid in zones_cfg:
        zdir = DATA_DIR / "zones" / zid
        _, stats = build_zone_landcover(zid, zdir, fetched[zid])
        report["comarcas"][zid] = stats
        print(
            f"  {zid:18s} open={stats['open_habitat_total_ha']:7.1f} ha ({stats['open_habitat_pct']:4.1f}%) "
            f"| cl={stats['clases_ha']} | burnt_zeroed={stats['quemado_anulado_ha']} ha"
        )

    # Sanity checks via load_raster_stack (fires=True) on known urban/water/burnt coordinates
    loaded = {z: load_raster_stack(DATA_DIR / "zones" / z, fires=True) for z in zones_cfg}
    failures = []
    for zid, label, lon, lat in SANITY_ZERO_POINTS:
        g, st = loaded[zid]
        ux, uy = wgs84_to_utm30n(lon, lat)
        rf, cf = g.xy_to_rowcol(ux, uy)
        r, c = int(round(float(rf))), int(round(float(cf)))
        val = int(round(float(st["open_habitat_id"][r, c])))
        ok = val == 0
        report["sanity_checks_cero"].append(
            {"zone": zid, "label": label, "lon": lon, "lat": lat, "open_habitat_id": val, "ok": ok}
        )
        if not ok:
            failures.append((zid, label, val))
        print(f"  [SANITY {'OK' if ok else 'FAIL'}] {zid:18s} {label:42s} -> open_habitat_id={val}")

    out_path = DATA_DIR / "validation" / "landcover_layers.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path}")
    if failures:
        raise SystemExit(f"Sanity check failures (expected 0): {failures}")


if __name__ == "__main__":
    main()

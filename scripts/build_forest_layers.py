#!/usr/bin/env python3
"""Genera `forest.npz`: árbol, cobertura y suelo con datos oficiales donde antes había una fórmula.

`geo/pilot_data.py` inventaba el bosque y el suelo según la altitud donde no había cartografía: casi toda
Castilla y León y los bordes de las comarcas madrileñas. Aquí se sustituye por:
  - Árbol y cobertura: Mapa Forestal de España, «foto fija» del Ministerio (WFS abierto de iepnb.gob.es).
    Lo que el mapa no cubre con árboles o jaral queda sin bosque: pueblos, embalses, cultivos y pastos.
  - Suelo (pH y arena): litología de la Junta de Castilla y León, con el mismo criterio que en Madrid.
Dentro de Madrid no se toca nada: ya usa el mapa regional con LiDAR. Sirve de examen: ahí los dos mapas
tienen que coincidir, y el resultado queda en data/validation/forest_layers.json.

`load_raster_stack` aplica `forest.npz` por encima de layers.npz. Después de ejecutar este script hay que
repetir build_fire_layers.py y build_legal_layers.py, que usan el bosque.

Uso:  pip install rasterio requests && PYTHONPATH=src python3 scripts/build_forest_layers.py        (--refresh vuelve a descargar)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
import requests

from boletus_madrid.config import DATA_DIR, load_regional_zones
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.vector_ingest import (
    MFE25_CODE_TO_HOST,
    map_idecyl_lithology,
    soil_under_trees,
)

RAW = DATA_DIR / "raw" / "forest_oficial"
MFE = "https://iepnb.gob.es/geoserver/foto_fija_mfe/ows"
MFE_LAYER = "foto_fija_mfe:foto_fija_avance_form_arbolada"
LITHO = "https://idecyl.jcyl.es/geoserver/geologia/wfs"
MADRID = ("https://idem.comunidad.madrid/geoidem/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature"
          "&TYPENAMES=Comun:IDEM_V_MUNICIPIOS&OUTPUTFORMAT=application/json&SRSNAME=EPSG:25830")
CYL_ZONES = ("soria_pinar_grande", "soria_urbion", "segovia_montes", "avila_gredos")


def _cached(name: str, refresh: bool, url: str, params: dict | None = None) -> dict:
    path = RAW / f"{name}.json"
    if refresh or not path.exists():
        r = requests.get(url, params=params, timeout=280)
        r.raise_for_status()
        data = r.json()
        if data.get("numberMatched", 0) not in (0, "unknown") and data["numberMatched"] != len(data["features"]):
            raise RuntimeError(f"{name}: descarga incompleta")
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def _wfs(layer: str, **extra) -> dict:
    return dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=layer,
                outputFormat="application/json", srsName="EPSG:25830", **extra)


def host_and_species(p: dict) -> tuple:
    """(host_id, código MFE de la especie que lo decide). Mismo criterio que en Madrid: la primera que da boletos."""
    for k in ("id_sp1", "id_sp2", "id_sp3"):
        code = int(p.get(k) or 0)
        if code in MFE25_CODE_TO_HOST:
            return MFE25_CODE_TO_HOST[code], code
    if any("jaral" in str(p.get(k) or "").lower() for k in ("nb_format", "nb_format2")):
        return 6, 0
    return 0, 0


def canopy(p: dict) -> float:
    cover = float(p.get("nm_fccarb") or 0)
    # Jaral denso: poca copa pero mucha sombra al suelo, como en map_idem_mtforest_properties
    return max(cover, 52.0) if host_and_species(p)[0] == 6 else min(cover, 98.0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    madrid = _cached("madrid_municipios", args.refresh, MADRID)
    zones = {z: DATA_DIR / "zones" / z for z in load_regional_zones()}
    grids = {z: load_raster_stack(d, forest=False, fires=False) for z, d in zones.items()}

    def fetch(z):
        g = grids[z][0]
        box = f"{g.min_x},{g.min_y},{g.max_x},{g.max_y}"
        cql = (f"BBOX(geom,{box},'EPSG:25830') AND "
               "(id_sp1>0 OR nb_format LIKE '%aral%' OR nb_format2 LIKE '%aral%')")
        trees = _cached(f"mfe_{z}", args.refresh, MFE, _wfs(MFE_LAYER, cql_filter=cql))
        rock = _cached(f"litologia_{z}", args.refresh, LITHO,
                       _wfs("geologia:geolog_cyl_litologia", bbox=box + ",urn:ogc:def:crs:EPSG::25830"))
        return z, trees, rock

    report = {"generado": date.today().isoformat(), "fuentes": f"MFE {MFE_LAYER}; IDECyL geolog_cyl_litologia", "comarcas": {}}
    with ThreadPoolExecutor(3) as pool:
        sources = list(pool.map(fetch, zones))
    for zid, trees, rock in sources:
        grid, old = grids[zid]
        ha = grid.resolution_m ** 2 / 1e4

        def burn(gj, fn, default=0.0):
            shapes = [(f["geometry"], fn(f["properties"])) for f in gj["features"] if f.get("geometry")]
            where = from_origin(grid.min_x, grid.max_y, grid.resolution_m, grid.resolution_m)
            return rasterize(shapes, out_shape=(grid.height, grid.width), transform=where, fill=default, dtype="float32")

        in_madrid = burn(madrid, lambda p: 1.0) > 0.5
        # Las comarcas de Castilla y León nunca usaron el mapa de Madrid, ni en su borde
        replace = np.ones_like(in_madrid) if zid in CYL_ZONES else ~in_madrid
        host = burn(trees, lambda p: float(host_and_species(p)[0]))
        species = burn(trees, lambda p: float(host_and_species(p)[1]))
        cover = burn(trees, canopy)
        ph = burn(rock, lambda p: map_idecyl_lithology(p["significado"])[0], np.nan)
        sand = burn(rock, lambda p: map_idecyl_lithology(p["significado"])[1], np.nan)
        ph, sand, _ = soil_under_trees(host, ph, sand)
        soil = replace & np.isfinite(ph) & ~in_madrid

        before = np.rint(old["host_id"]).astype(int)
        after = np.where(replace, host, old["host_id"])
        np.savez_compressed(
            zones[zid] / "forest.npz",
            forest_official=replace.astype(np.uint8),
            host_id=after.astype(np.uint8),
            tree_species=species.astype(np.int16),
            fcc_pct=np.where(replace, cover, -1).astype(np.int16),
            soil_ph_x100=np.where(soil, np.round(np.nan_to_num(ph) * 100), -1).astype(np.int16),
            soil_sand_pct=np.where(soil, np.nan_to_num(sand), -1).astype(np.int16),
        )
        row = {
            "sustituido_pct": round(100 * float(replace.mean()), 1),
            "suelo_sustituido_pct": round(100 * float(soil.mean()), 1),
            "arbol_que_cambia_pct_de_lo_sustituido": round(100 * float((before != host)[replace].mean()), 1),
            "bosque_antes_ha": round(float((before > 0).sum()) * ha), "bosque_ahora_ha": round(float((after > 0).sum()) * ha),
            "suelo_calizo_ha": round(float((soil & (ph > 7)).sum()) * ha),
        }
        if zid not in CYL_ZONES:
            row["examen_madrid_coincide_pct"] = round(100 * float((before == host)[in_madrid].mean()), 1)
        report["comarcas"][zid] = row
        print(zid, json.dumps(row, ensure_ascii=False))
    (DATA_DIR / "validation" / "forest_layers.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

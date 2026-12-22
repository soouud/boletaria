#!/usr/bin/env python3
"""Compara las zonas legales de la app (`legal_zone`) con los límites oficiales. No modifica ningún ráster.

Fuentes:
  - Parque Nacional de la Sierra de Guadarrama, mapa interactivo de setas: cotos micológicos y zonas de
    recolección prohibida. Cubre su Área de Influencia Socioeconómica, no toda la comarca.
  - Comunidad de Madrid (IDEM), Espacios Naturales Protegidos: Hayedo de Montejo.

Errores que busca:
  FALSO PERMITIDO  la app deja recolectar donde está prohibido (el peligroso: puede acabar en multa).
  FALSO PROHIBIDO  la app prohíbe donde hay un coto oficial con permiso.
  PERMISO AJENO    la app manda a sacar el permiso a un ayuntamiento que no gestiona ese coto.

Uso:  PYTHONPATH=src python3 scripts/audit_legal_zones.py        (--refresh vuelve a descargar)
Termina con código 1 si queda algún falso permitido de más de 20 ha.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import sys

import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import utm30n_to_wgs84
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.vector_ingest import rasterize_geojson_polygons
from boletus_madrid.model.engine import _resolve_permit_info

RAW = DATA_DIR / "raw" / "legal_oficial"
PNSG = "https://www.parquenacionalsierraguadarrama.es/map/setas/layers/"
IDEM = ("https://idem.comunidad.madrid/geoidem/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature"
        "&TYPENAMES=LugaresProtegidos:IDEM_MA_ENP&OUTPUTFORMAT=application/json")
SOURCES = {
    "cotos.js": PNSG + "Cotosmicologicos.js",
    "prohibido.js": PNSG + "Zonasderecoleccionprohibida.js",
    "enp.geojson": IDEM,
}
# Los límites se dibujan a 50 m por píxel: por debajo de esto son bordes, no errores
MIN_HA = 20.0


def _load(name: str, refresh: bool) -> dict:
    path = RAW / name
    if refresh or not path.exists():
        r = requests.get(SOURCES[name], timeout=90, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    text = path.read_text(encoding="utf-8")
    return json.loads(re.sub(r"^\s*var \w+\s*=\s*", "", text).strip().rstrip(";"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    cotos, banned, enp = (_load(n, args.refresh) for n in SOURCES)
    for i, f in enumerate(cotos["features"], 1):
        f["properties"]["idx"] = i
    owner = {f["properties"]["idx"]: f["properties"] for f in cotos["features"]}

    out = {"generado": date.today().isoformat(), "comarcas": {}}
    dangerous = False
    for zid in load_zones_config():
        grid, st = load_raster_stack(DATA_DIR / "zones" / zid)
        app = np.rint(st["legal_zone"]).astype(int)
        coto = rasterize_geojson_polygons(cotos, grid, lambda p: float(p["idx"]), 0.0, coords_are_wgs84=True).astype(int)
        ban = rasterize_geojson_polygons(banned, grid, lambda p: 1.0, 0.0, coords_are_wgs84=True) > 0.5
        hayedo = rasterize_geojson_polygons(
            enp, grid, lambda p: 1.0 if "Hayedo de Montejo" in str(p.get("DS_NOMBRE")) else None, 0.0,
            coords_are_wgs84=False) > 0.5
        ban |= hayedo
        if not (coto.any() or ban.any()):
            out["comarcas"][zid] = {"comprobada": False, "prohibido_app_ha": None}
            print(f"\n{zid}: SIN COMPROBAR, estas fuentes no la cubren")
            continue

        def ha(mask) -> float:
            return round(float(mask.sum()) * grid.resolution_m ** 2 / 1e4, 1)

        false_ok = (app != 0) & ban
        false_ban = (app == 0) & (coto > 0) & ~ban
        x, y = grid.meshgrid_xy()
        lon, lat = utm30n_to_wgs84(x, y)
        wrong = Counter()
        for r, c in zip(*np.nonzero((coto > 0) & ~ban)):
            shown = _resolve_permit_info(zid, float(lon[r, c]), float(lat[r, c]), 1).get("municipality", "")
            real = str(owner[coto[r, c]]["Municipio"])
            if zid == "guadarrama_lozoya" and shown != real:
                state = "visible" if app[r, c] == 1 else "oculto tras otra clase"
                wrong[f"{real} -> {shown} ({state})"] += grid.resolution_m ** 2 / 1e4
        by_coto = {}
        for i in np.unique(coto[false_ban]):
            p = owner[int(i)]
            name = f"{p['Municipio']} · {p['Nombre']} ({p['Clave']})"
            by_coto[name] = round(by_coto.get(name, 0.0) + ha(false_ban & (coto == i)), 1)
        res = {
            "comprobada": True, "prohibido_app_ha": ha(app == 0), "prohibido_oficial_ha": ha(ban),
            "falso_permitido_ha": ha(false_ok), "de_ello_hayedo_de_montejo_ha": ha(false_ok & hayedo),
            "falso_prohibido_ha": ha(false_ban),
            "falso_prohibido_por_coto_ha": {k: v for k, v in sorted(by_coto.items(), key=lambda t: -t[1]) if v >= 5},
            "permiso_de_otro_ayuntamiento_ha": {k: round(v, 1) for k, v in wrong.most_common()},
        }
        out["comarcas"][zid] = res
        dangerous |= res["falso_permitido_ha"] > MIN_HA
        print(f"\n{zid}")
        for k, v in res.items():
            print(f"  {k}: {v}")

    path = DATA_DIR / "validation" / "legal_zones_audit.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 1 if dangerous else 0


if __name__ == "__main__":
    sys.exit(main())

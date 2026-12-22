#!/usr/bin/env python3
"""Compara las zonas legales de la app (`legal_zone`) con los límites oficiales. No modifica ningún ráster.

Fuentes:
  - Parque Nacional de la Sierra de Guadarrama, mapa interactivo de setas: cotos micológicos y zonas de
    recolección prohibida. Cubre su Área de Influencia Socioeconómica, no toda la comarca.
  - Comunidad de Madrid (IDEM), Espacios Naturales Protegidos: Hayedo de Montejo.

Errores que busca:
  FALSO PERMITIDO  la app deja recolectar donde está prohibido (el peligroso: puede acabar en multa).
  FALSO PROHIBIDO  la app prohíbe donde hay un coto oficial con permiso.
  PERMISO AJENO    la app identifica el punto con un coto distinto del oficial.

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
from boletus_madrid.geo.vector_ingest import rasterize_geojson_polygons
from boletus_madrid.model.engine import BoletusEngine

RAW = DATA_DIR / "raw" / "legal_oficial"
PNSG = "https://www.parquenacionalsierraguadarrama.es/map/setas/layers/"
IDEM = "https://idem.comunidad.madrid/geoidem/wfs?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json&TYPENAMES="
SOURCES = {
    "cotos": PNSG + "Cotosmicologicos.js",
    "prohibido": PNSG + "Zonasderecoleccionprohibida.js",
    "parque": PNSG + "ParqueNacional.js",
    "enp": IDEM + "LugaresProtegidos:IDEM_MA_ENP",
    "zonificacion": IDEM + "Zonas:IDEM_MA_PNSG_ZONIFICACION",
    "montes_up": IDEM + "Zonas:IDEM_MA_MONTES_UP",
}
ZONES_COVERED = ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "segovia_montes")
# Los límites se dibujan a 50 m por píxel: por debajo de esto son bordes, no errores
MIN_HA = 20.0


def load_source(name: str, refresh: bool = False) -> dict:
    path = RAW / f"{name}.json"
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
    cotos, banned, enp = (load_source(n, args.refresh) for n in ("cotos", "prohibido", "enp"))
    for i, f in enumerate(cotos["features"], 1):
        f["properties"]["idx"] = i
    owner = {f["properties"]["idx"]: f["properties"] for f in cotos["features"]}

    out = {"generado": date.today().isoformat(), "comarcas": {}}
    dangerous = False
    for zid, zcfg in load_zones_config().items():
        engine = BoletusEngine(pilot_dir=DATA_DIR / "zones" / zid, cfg=zcfg)
        grid, st = engine.grid, engine.static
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
        wrong = Counter()
        for r, c in zip(*np.nonzero((coto > 0) & ~ban & (app == 1))):
            info = engine.legal_info(int(r), int(c), "2026-10-20")
            real = owner[coto[r, c]]
            if str(real["Clave"]) not in info["label"]:
                wrong[f"{real['Municipio']} {real['Clave']} -> {info['label']}"] += grid.resolution_m ** 2 / 1e4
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
            "permiso_de_otro_gestor_ha": {k: round(v, 1) for k, v in wrong.most_common()},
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

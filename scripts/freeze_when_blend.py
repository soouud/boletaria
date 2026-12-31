#!/usr/bin/env python3
"""Escribe `data/models/boletus_when_blend_v1.json`: las tablas que ponen el modelo congelado en la escala de la app.

Se ejecutó una vez. Para cada boleto recorre 2016-2025 en las ocho comarcas, calcula la nota de la fórmula en un
punto medio y la del modelo congelado, y guarda los percentiles de las dos. No usa citas ni cosechas. Si el fichero existe, no lo toca.

Uso:  PYTHONPATH=src python3 scripts/freeze_when_blend.py        (unos segundos)
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import json

import numpy as np

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.model import shadow, when_blend as wb
from boletus_madrid.model.engine import BoletusEngine

WEIGHT, MAX_FACTOR, SOFTENING = 0.5, 2.0, 0.3  # el último se eligió con citas de 2010-2026 (MEZCLA_BOLETUS.md)
STEPS = np.linspace(0.0, 1.0, 201)


def one_zone(zone_id: str) -> dict:
    eng = BoletusEngine(pilot_dir=DATA_DIR / "zones" / zone_id, cfg=load_zones_config()[zone_id])
    profiles = load_species_profiles()
    past = shadow.load_model()["past_scores"][int(np.flatnonzero(shadow.load_model()["zones"] == zone_id)[0])]
    out = {s: [] for s in shadow.SPECIES}
    for k in range(0, 365, 2):
        day = date(2025, 1, 1) + timedelta(days=k)
        doy = day.timetuple().tm_yday
        for w in eng._typical_years(day.isoformat(), "climatology_10y"):
            year = int(w.dates[-1][:4])
            for i, s in enumerate(shadow.SPECIES):
                weeks = past[i, year - wb.FIRST_PAST_YEAR]
                ok = np.isfinite(weeks)
                score = float(np.interp(doy, 4.0 + 7.0 * np.flatnonzero(ok), weeks[ok]))
                out[s].append((wb.reference_fruiting(zone_id, w, profiles[s], doy)[0], score))
    return out


def main() -> None:
    if wb.TABLES_PATH.exists():
        raise SystemExit("Ya está congelado. Para otra versión, cambia TABLES_ID y TABLES_PATH.")
    with ProcessPoolExecutor(4) as pool:
        zones = list(pool.map(one_zone, load_zones_config()))
    species = {}
    for s in shadow.SPECIES:
        app, frozen = np.array([p for z in zones for p in z[s]]).T
        q_app, q_frozen = np.quantile(app, STEPS), np.quantile(frozen, STEPS)
        species[s] = {"frozen": q_frozen.round(5).tolist(), "app": q_app.round(5).tolist()}
        print(s, len(app), "días; por encima de 0,55:", round(float((app >= 0.55).mean()), 3))
    wb.TABLES_PATH.write_text(json.dumps({"tables_id": wb.TABLES_ID, "frozen_model": shadow.MODEL_ID, "frozen_weight": WEIGHT,
                                          "max_factor": MAX_FACTOR, "softening": SOFTENING, "species": species}), encoding="utf-8")
    print("TABLES_SHA256 =", wb.file_sha256())


if __name__ == "__main__":
    main()

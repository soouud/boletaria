#!/usr/bin/env python3
"""Escribe `data/models/colmenillas_blind_v1.json`: la regla del estudio y sus notas de 2016-2025 en cada comarca.

Solo se ejecutó una vez. Se guarda para que se vea de dónde sale el fichero: si ya existe, no lo toca.
"""

from __future__ import annotations

from datetime import date, timedelta
import gzip
import json

import numpy as np

from boletus_madrid.config import DATA_DIR
from boletus_madrid.model import blind_morel as bm

STUDY = DATA_DIR / "validation" / "colmenillas_when_study.json"


def main() -> None:
    if bm.MODEL_PATH.exists():
        raise SystemExit("Ya está congelado. Para otra versión, cambia MODEL_ID y MODEL_PATH.")
    r = json.loads(STUDY.read_text(encoding="utf-8"))["regla_congelada"]
    rule = {"model_id": bm.MODEL_ID, "frozen_on": "2026-12-31", "peak_doy": r["epoca_dia_del_pico"], "rise_days": r["epoca_anchura_antes_dias"],
            "fall_days": r["epoca_anchura_despues_dias"], "weights": r["a_b_c_d"], "top": r["techo"], "zones": {}}
    m = np.load(DATA_DIR / "models" / "boletaculo_shadow_v1.npz")
    for zone, elev in zip(m["zones"].tolist(), m["zone_elev_m"].tolist()):
        c = json.loads(gzip.open(DATA_DIR / "climate" / f"{zone}_2016_2025.json.gz").read())
        dz = bm.LAPSE_C_PER_M * (elev - c["elevation_m"])
        it, ip = c["fields"].index("temp_2m_c"), c["fields"].index("precip_mm")
        past = []
        for year in range(2016, 2026):
            row = []
            for k in range(136):
                day = date(year, *bm.FIRST_DAY) + timedelta(days=k)
                back = [c["records"][(day - timedelta(days=j)).isoformat()] for j in range(bm.RAIN_DAYS)]
                rain, temp = sum(b[ip] for b in back), np.mean([b[it] for b in back[: bm.TEMP_DAYS]]) + dz
                row.append(round(float(bm.log_score(rule, day.timetuple().tm_yday, rain, temp)), 3))
            past.append(row)
        rule["zones"][zone] = {"elev_m": elev, "past": past}
    bm.MODEL_PATH.write_text(json.dumps(rule), encoding="utf-8")
    print("Congelado. MODEL_SHA256 =", bm.file_sha256())


if __name__ == "__main__":
    main()

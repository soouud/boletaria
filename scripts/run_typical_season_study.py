#!/usr/bin/env python3
"""¿Cómo se calcula mejor el potencial «habitual» de una fecha, sin saber el tiempo que hará?

Compara dos formas de usar el mismo modelo y el mismo ERA5, sin tocar ningún umbral:
  - antes:  promediar el tiempo de los años y pasar ese otoño medio por el modelo;
  - ahora:  pasar cada año por el modelo y promediar los resultados.
Pregunta: distinguir la fecha de una cita de otras del año. Citas que el modelo nunca vio (run_external_validation.py);
el año de la cita no se usa. También mide cuánto separa cada forma unos días de otros.

Uso:  PYTHONPATH=src:scripts python3 scripts/run_typical_season_study.py
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
import json

import numpy as np

import run_external_validation as ext
import run_honest_validation as hv
from boletus_madrid.config import DATA_DIR, load_species_profiles
from boletus_madrid.model.engine import _doy_to_solar_key
from boletus_madrid.model.suitability import compute_dynamic_fruiting
from boletus_madrid.weather.downscale import downscale_microclimate

YEARS = range(2010, 2026)
FIELDS = ("precip_mm", "temp_2m_c", "soil_temp_c", "soil_moisture", "wind_kmh", "et0_mm", "temp_min_c")


def main() -> None:
    profiles = load_species_profiles()
    recs = ext.load_citations(profiles)
    wx = ext.load_cells(sorted({r["cell"] for r in recs}))
    index = {d: i for i, d in enumerate(next(iter(wx.values()))[1].dates)}
    terrain = ext.neutral_terrain(profiles)

    def run(sp, w, key):
        micro = downscale_microclimate(terrain, w, solar_key=key, solar_stats=(float(terrain[key][0]), 1.0))
        return float(compute_dynamic_fruiting(np.ones(1), micro, profiles[sp])["dynamic_fruiting"][0])

    memo: dict = {}

    def typical(sp, cell, doy, skip):
        k = (sp, cell, doy, skip)
        if k not in memo:
            wins = []
            for y in YEARS:
                i = index[(date(y, 1, 1) + timedelta(days=int(doy) - 1)).isoformat()]
                if y != skip and i >= 28 and wx[cell][0][i - 28 : i + 1].all():
                    wins.append(hv._window(wx[cell][1], i))
            key = _doy_to_solar_key((date(2025, 1, 1) + timedelta(days=int(doy) - 1)).isoformat())[1]
            mean = replace(wins[0], **{f: np.mean([getattr(w, f) for w in wins], axis=0) for f in FIELDS})
            memo[k] = run(sp, mean, key), float(np.mean([run(sp, w, key) for w in wins]))
        return memo[k]

    rng = np.random.default_rng(hv.SEED)
    rows, spread = [], {0: [], 1: []}
    for r in recs:
        doy = min(r["doy"], 365)
        pos = typical(r["sp"], r["cell"], doy, r["year"])
        neg = [typical(r["sp"], r["cell"], int(d), r["year"]) for d in rng.integers(1, 366, 20)]
        autumn = [typical(r["sp"], r["cell"], int(d), r["year"]) for d in range(258, 335, 11)]
        for k in (0, 1):
            spread[k].append(np.std([a[k] for a in autumn]))
        rows.append(dict(year=r["year"], month=int(r["iso"][5:7]), sp=r["sp"],
                         antes=hv._matched(pos[0], [n[0] for n in neg]), ahora=hv._matched(pos[1], [n[1] for n in neg])))
    out = {"generado": date.today().isoformat(), "citas": len(rows),
           "ahora_frente_a_antes": hv._summ(rows, "ahora", "antes"),
           "solo_otono": hv._summ([r for r in rows if r["month"] >= 9], "ahora", "antes")}
    vals = np.array(list(memo.values()))
    out["dias_por_encima_de_0_9_pct"] = {"antes": round(100 * float((vals[:, 0] > 0.9).mean()), 1),
                                         "ahora": round(100 * float((vals[:, 1] > 0.9).mean()), 1)}
    out["variacion_dentro_del_otono"] = {"antes": round(float(np.mean(spread[0])), 3), "ahora": round(float(np.mean(spread[1])), 3)}
    (DATA_DIR / "validation" / "typical_season_study.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

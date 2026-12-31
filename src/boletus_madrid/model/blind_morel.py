"""Frozen «when» rule for morels (genus Morchella), logged in parallel and never shown.

Season x rain of the last 29 days x mean temperature of the last 20 days. It says nothing about where, and
morels are not a species of the app: raw or undercooked they are toxic, and deadly Gyromitra fruits at the
same time. Why it exists, how weak it is and how it will be judged: docs/knowledge/expansion/COLMENILLAS.md

The numbers live in `data/models/colmenillas_blind_v1.json` and must not change: a new version gets a new
file and a new MODEL_ID.
"""

from __future__ import annotations

from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from ..config import DATA_DIR

MODEL_ID = "colmenillas-blind-v1"
MODEL_PATH = DATA_DIR / "models" / "colmenillas_blind_v1.json"
MODEL_SHA256 = "6a7fd6b15f59e48dd5d22b137b145d6a95dd3f78d97971165ebda6be0a45b5e0"
SPECIES = "colmenillas"
RAIN_DAYS, TEMP_DAYS = 29, 20
FIRST_DAY, LAST_DAY = (2, 1), (6, 15)  # outside these dates nothing is logged
LAPSE_C_PER_M = -0.0065

_CACHE: Dict[str, Any] = {}


def file_sha256(path: Path = MODEL_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_rule(path: Path = MODEL_PATH) -> Optional[Dict[str, Any]]:
    """The frozen numbers, or None if the file is missing or is not the one that was frozen."""
    key = str(path)
    if key not in _CACHE:
        ok = Path(path).exists() and file_sha256(path) == MODEL_SHA256
        _CACHE[key] = json.loads(Path(path).read_text(encoding="utf-8")) if ok else None
    return _CACHE[key]


def in_season(day: date) -> bool:
    return FIRST_DAY <= (day.month, day.day) <= LAST_DAY


def log_score(rule: Dict[str, Any], doy: Any, rain_mm: Any, temp_c: Any) -> np.ndarray:
    """Logarithm of the score, without the cap at 1: it keeps the order between very good days."""
    z = (np.asarray(doy, float) - rule["peak_doy"] + 183) % 366 - 183
    width = np.where(z < 0, rule["rise_days"], rule["fall_days"])
    season = np.log(np.exp(-(z**2) / (2 * width**2)) + 0.01)
    t = (np.asarray(temp_c, float) - 10.0) / 5.0
    a, b, c, d = rule["weights"]
    return a * season + b * np.sqrt(np.maximum(rain_mm, 0.0)) + c * t + d * t * t - rule["top"]


def predict_zone(zone_id: str, series: Any, targets: Sequence[str]) -> Dict[str, List[Dict[str, Any]]]:
    """Score (0..1) for each requested date in season. A date without its full 29 days gets no answer.

    `better_than_pct`: share of 2016-2025 whose same date scored lower in that zone. Orientative: those years
    come from ERA5 and the daily weather is corrected with AEMET stations.
    """
    rule = load_rule()
    if rule is None or zone_id not in rule["zones"] or series is None or not getattr(series, "dates", None):
        return {}
    zone = rule["zones"][zone_id]
    rain = {str(d)[:10]: float(v) for d, v in zip(series.dates, series.precip_mm)}
    dz = LAPSE_C_PER_M * (zone["elev_m"] - float(series.ref_elevation_m))
    temp = {str(d)[:10]: float(v) + dz for d, v in zip(series.dates, series.temp_2m_c)}
    out = []
    for iso in targets:
        day = date.fromisoformat(iso)
        if not in_season(day):
            continue
        back = [(day - timedelta(days=k)).isoformat() for k in range(RAIN_DAYS)]
        r = [rain.get(b, np.nan) for b in back]
        t = [temp.get(b, np.nan) for b in back[:TEMP_DAYS]]
        if not (np.isfinite(r).all() and np.isfinite(t).all()):
            continue
        s = float(log_score(rule, day.timetuple().tm_yday, np.sum(r), np.mean(t)))
        past = np.array([y[(day - date(day.year, *FIRST_DAY)).days] for y in zone["past"]])
        out.append({"date": iso, "score": round(min(1.0, float(np.exp(s))), 4), "better_than_pct": round(float((past < s).mean() * 100), 1)})
    return {SPECIES: out} if out else {}

"""«When» for boletus: half the app's formula, half the frozen season-and-year model (model/shadow.py).

It gives one factor per species, date and comarca that multiplies the fruiting of every slope:
  - the order of the slopes does not change, and where the formula says 0 it stays 0;
  - the score can at most double or halve, and never goes over the season limit;
  - the scale is kept: there are about as many «optimal» days as with the formula alone.
Without the last 90 days of weather the factor is 1 and the app works as before.

How it was tested and what it does not fix: docs/knowledge/meteo/MEZCLA_BOLETUS.md
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

from ..config import DATA_DIR
from ..weather.downscale import downscale_microclimate
from . import shadow
from .suitability import compute_dynamic_fruiting

TABLES_ID = "boletus-when-blend-v2"
FORMULA_ID = "boletus-formula-v2"  # the formula on its own, logged every day to examine each half separately
TABLES_PATH = DATA_DIR / "models" / "boletus_when_blend_v2.json"
TABLES_SHA256 = "ed802a8df4ac9e08114397bf5b39c40ce8b793936511b88485a084731907318d"
FIRST_PAST_YEAR = 2010  # first year of `past_scores` in the frozen model

_CACHE: Dict[str, Any] = {}


def file_sha256(path: Path = TABLES_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_tables(path: Path = TABLES_PATH) -> Optional[Dict[str, Any]]:
    """The frozen percentile tables, or None if the file is missing or is not the one that was tested."""
    key = str(path)
    if key not in _CACHE:
        ok = Path(path).exists() and file_sha256(path) == TABLES_SHA256
        raw = json.loads(Path(path).read_text(encoding="utf-8")) if ok else None
        if raw is not None:
            raw["species"] = {s: {k: np.array(v) for k, v in t.items()} for s, t in raw["species"].items()}
        _CACHE[key] = raw
    return _CACHE[key]


def uses_blend(profile: Dict[str, Any]) -> bool:
    return bool(profile.get("when_blend")) and load_tables() is not None and shadow.load_model() is not None


def level_from_score(species: str, frozen_score: float) -> float:
    """The frozen model's score on the app's 0..1 scale (same percentile over 2016-2025 in the eight comarcas)."""
    t = load_tables()["species"][species]
    return float(np.interp(frozen_score, t["frozen"], t["app"]))


def level_from_weather(zone_id: str, species: str, series: Any, target_iso: str) -> Optional[float]:
    """Level for a real date. `series` must cover the previous 90 days; otherwise there is no answer."""
    rows = shadow.predict_zone(zone_id, series, [target_iso], (species,)).get(species)
    return level_from_score(species, rows[0]["score"]) if rows else None


def level_in_past_year(zone_id: str, species: str, year: int, doy: int) -> Optional[float]:
    """Level of the same date in a past year, from the frozen weekly scores (no steps between weeks)."""
    m = shadow.load_model()
    if m is None or zone_id not in m["zones"]:
        return None
    zone = int(np.flatnonzero(m["zones"] == zone_id)[0])
    past = m["past_scores"][zone, shadow.SPECIES.index(species)]
    if not 0 <= year - FIRST_PAST_YEAR < len(past):
        return None
    weeks = past[year - FIRST_PAST_YEAR]
    ok = np.isfinite(weeks)
    if not ok.any():
        return None
    centres = 4.0 + 7.0 * np.arange(len(weeks))
    return level_from_score(species, float(np.interp(doy, centres[ok], weeks[ok])))


def zone_elevation_m(zone_id: str) -> Optional[float]:
    m = shadow.load_model()
    if m is None or zone_id not in m["zones"]:
        return None
    return float(m["zone_elev_m"][int(np.flatnonzero(m["zones"] == zone_id)[0])])


def reference_fruiting(zone_id: str, weather: Any, profile: Dict[str, Any], doy: int) -> Tuple[float, float]:
    """What the formula gives at an average wooded spot of the comarca, and the season limit of that day."""
    spot = dict(dem=zone_elevation_m(zone_id), twi=6.8, fcc_pct=60.0, wind_exposure=0.4, soil_sand_pct=60.0, solar_mid_autumn=0.0)
    micro = downscale_microclimate({k: np.array([v]) for k, v in spot.items()}, weather, solar_stats=(0.0, 1.0), profile=profile)
    res = compute_dynamic_fruiting(np.ones(1, np.float32), micro, profile, doy=doy)
    return float(res["dynamic_fruiting"][0]), float(res["season_score"][0]) if "season_score" in res else 1.0


def factor(reference: float, level: float) -> float:
    """1 when both models agree; between 0.5 and 2 when they do not. It moves smoothly also when the formula is near 0."""
    t = load_tables()
    w, soft = t["frozen_weight"], t["softening"]
    return min((1.0 - w) + w * (level + soft) / (reference + soft), t["max_factor"])


def one_number_maps(shape: Tuple[int, ...], level: float, k: float) -> Dict[str, np.ndarray]:
    """Same value on every slope, readable as a map but without taking its memory."""
    return {"months_score": np.broadcast_to(np.float32(level), shape), "when_factor": np.broadcast_to(np.float32(k), shape)}


def apply(dyn: Dict[str, np.ndarray], static_habitat: np.ndarray, k: float, season_limit: float, level: float) -> Dict[str, np.ndarray]:
    fruiting = np.minimum(dyn["dynamic_fruiting"] * np.float32(k), np.float32(season_limit)).astype(np.float32)
    return {
        **dyn,
        "dynamic_fruiting": fruiting,
        "final_suitability": np.clip(static_habitat * fruiting, 0.0, 1.0).astype(np.float32),
        **one_number_maps(fruiting.shape, level, k),
    }

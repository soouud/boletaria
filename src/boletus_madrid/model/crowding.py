"""How many other mushroom seekers to expect at a spot on a day: low, medium or high.

It is shown next to the suitability score and never multiplied into it: nobody has measured how many mushrooms are left
after a busy Saturday, so mixing them would invent precision. All constants come from scripts/run_crowding_study.py
(data/validation/crowding_study.json), measured on visits by people who record fungi in GBIF within the 8 comarcas,
except the weekend factor, halfway between those visits (1.9) and the counters of the Guadarrama National Park (2.95).
Such observers are not exactly pickers; daily permits sold would be the right data.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
import math
from typing import Any, Dict, Optional, Tuple

import numpy as np

# Visits per area of woodland fall with the walk from the nearest road: 1 at the road, a few per cent beyond an hour
WALK_SCALE_MIN = 14.0
WALK_FLOOR = 0.04
NON_WORKING_FACTOR = 2.4
# Drizzle does not keep people at home; a wet day does
WET_DAY_MM = 5.0
WET_DAY_FACTOR = 0.6
# Visits per day in each month, with October-November as 1
MONTH_FACTOR = {1: 0.22, 2: 0.21, 3: 0.22, 4: 0.25, 5: 0.44, 6: 0.37, 7: 0.15, 8: 0.10, 9: 0.39, 10: 1.0, 11: 1.0, 12: 0.31}
# 1 = beside the road on a working day in October
HIGH, MEDIUM = 1.1, 0.25

LEVELS = ("baja", "media", "alta")
MONTHS_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
_FIXED = {(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)}
_CYL_ZONES = {"soria_pinar_grande", "soria_urbion", "segovia_montes", "avila_gredos", "burgos_pinares"}
_CLM_ZONES = {"cantalojas_galve"}


@lru_cache(maxsize=64)
def _easter(year: int) -> date:
    a, (b, c) = year % 19, divmod(year, 100)
    d, e = divmod(b, 4)
    h = (19 * a + b - d - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    month, day = divmod(h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114, 31)
    return date(year, month, day + 1)


def _holiday(d: date, zone_id: str) -> bool:
    """National holidays, plus Madrid's everywhere, region and city (most visitors come from there), and each region's own in its zones.

    Holidays moved from a Sunday to Monday are decided every year and are not included.
    """
    if (d.month, d.day) in _FIXED or (d.month, d.day) in ((5, 2), (11, 9)) or zone_id in _CYL_ZONES and (d.month, d.day) == (4, 23):
        return True
    if zone_id in _CLM_ZONES and (d.month, d.day) == (5, 31):
        return True
    return d in (_easter(d.year) - timedelta(days=2), _easter(d.year) - timedelta(days=3))


def is_non_working(d: date, zone_id: str = "") -> bool:
    """Weekend, holiday, or a single working day between two of them (puente)."""
    def off(x: date) -> bool:
        return x.weekday() >= 5 or _holiday(x, zone_id)
    return off(d) or off(d - timedelta(days=1)) and off(d + timedelta(days=1))


def walk_factor(minutes: Any) -> Any:
    return WALK_FLOOR + (1.0 - WALK_FLOOR) * np.exp(-np.asarray(minutes, dtype=np.float64) / WALK_SCALE_MIN)


def day_factor(date_iso: str, zone_id: str = "", rain_mm: Optional[float] = None) -> float:
    d = date.fromisoformat(date_iso[:10])
    wet = WET_DAY_FACTOR if rain_mm is not None and rain_mm >= WET_DAY_MM else 1.0
    return MONTH_FACTOR[d.month] * (NON_WORKING_FACTOR if is_non_working(d, zone_id) else 1.0) * wet


def level_grid(minutes: Any, factor: float) -> np.ndarray:
    """0 low, 1 medium, 2 high."""
    index = factor * walk_factor(minutes)
    return (index >= MEDIUM).astype(np.int8) + (index >= HIGH).astype(np.int8)


def quiet_after_min(factor: float) -> int:
    """Walk beyond which that day's crowd is low; 0 when it is low everywhere."""
    share = (MEDIUM / factor - WALK_FLOOR) / (1.0 - WALK_FLOOR)
    return 0 if share >= 1.0 else int(math.ceil(-WALK_SCALE_MIN * math.log(max(share, 1e-6))))


def day_words(date_iso: str, zone_id: str = "", rain_mm: Optional[float] = None) -> str:
    d = date.fromisoformat(date_iso[:10])
    kind = "día no laborable" if is_non_working(d, zone_id) else "día laborable"
    wet = ", con lluvia" if rain_mm is not None and rain_mm >= WET_DAY_MM else ""
    return f"{kind} de {MONTHS_ES[d.month - 1]}{wet}"


def walk_words(minutes: float) -> str:
    if minutes >= 240:
        return "a más de 4 horas a pie de la carretera más cercana"
    return "junto a la carretera" if minutes < 3 else f"a unos {minutes:.0f} min a pie de la carretera más cercana"


def known_rain(weather: Any) -> Optional[float]:
    """Rain on the last day of a series, or None when the series is only typical weather."""
    source = str(getattr(weather, "source", "")).lower()
    if "open-meteo" not in source and "aemet" not in source or "climatolog" in source:
        return None
    return float(weather.precip_mm[-1])


def describe_point(minutes: float, date_iso: str, zone_id: str = "", rain_mm: Optional[float] = None) -> Dict[str, Any]:
    factor = day_factor(date_iso, zone_id, rain_mm)
    level = LEVELS[int(level_grid(minutes, factor))]
    quiet = quiet_after_min(factor)
    detail = f"{walk_words(minutes)}, un {day_words(date_iso, zone_id, rain_mm)}.".capitalize()
    if level != "baja":
        detail += f" Ese día baja a partir de unos {quiet} min andando."
    return {
        "level": level, "label": f"Afluencia {level}", "walk_min": int(round(min(minutes, 250))), "quiet_after_min": quiet,
        "detail": detail, "estimate": True,
        "note": "Estimación: no cuenta personas ni sabe si hay sitio para aparcar. El porcentaje no la descuenta.",
    }


def shares(minutes: np.ndarray, factor: float) -> Tuple[float, float, float]:
    """Percentage of cells with low, medium and high crowd."""
    counts = np.bincount(level_grid(minutes, factor).ravel(), minlength=3)
    return tuple(100.0 * counts / max(1, counts.sum()))  # type: ignore[return-value]


def describe_area(minutes: np.ndarray, date_iso: str, zone_id: str = "", rain_mm: Optional[float] = None) -> str:
    """One sentence about a set of woodland cells."""
    factor = day_factor(date_iso, zone_id, rain_mm)
    pct = shares(minutes, factor)
    parts = [f"{LEVELS[i]} en el {pct[i]:.0f} %" for i in (2, 1, 0) if pct[i] >= 1]
    where = f"{LEVELS[int(np.argmax(pct))]} en todo el bosque" if len(parts) == 1 else f"{', '.join(parts[:-1])} y {parts[-1]} del bosque"
    quiet = quiet_after_min(factor)
    tail = f" Baja a partir de unos {quiet} min a pie de la carretera." if quiet and pct[0] >= 1 and len(parts) > 1 else ""
    return f"un {day_words(date_iso, zone_id, rain_mm)}, afluencia {where}.{tail}"

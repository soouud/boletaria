"""Days of the week when the rules of a region forbid gathering, and its holidays.

In La Rioja nobody may pick mushrooms on Mondays or Tuesdays unless it is a national or regional holiday. Each permit of
config/legal_refs*.json says which weekdays it closes (`closed_weekdays`, 0 = Monday) and whose holidays count (`region`).
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Dict, Optional

DAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
NATIONAL = {(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)}
REGIONAL = {"La Rioja": {(6, 9)}}


@lru_cache(maxsize=64)
def easter(year: int) -> date:
    a, (b, c) = year % 19, divmod(year, 100)
    d, e = divmod(b, 4)
    h = (19 * a + b - d - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    month, day = divmod(h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114, 31)
    return date(year, month, day + 1)


def is_public_holiday(d: date, region: str = "") -> bool:
    """National, or of that region. Holidays moved from a Sunday to the Monday are decided every year: here they do not count."""
    if (d.month, d.day) in NATIONAL or (d.month, d.day) in REGIONAL.get(region, ()):
        return True
    return d in (easter(d.year) - timedelta(days=2), easter(d.year) - timedelta(days=3))


def closes(ref: Optional[Dict[str, Any]], date_iso: str) -> bool:
    """Whether the rule behind a permit forbids gathering that day of the week."""
    days = (ref or {}).get("closed_weekdays")
    if not days:
        return False
    d = date.fromisoformat(str(date_iso)[:10])
    return d.weekday() in days and not is_public_holiday(d, str(ref.get("region") or ""))


def next_open(ref: Dict[str, Any], date_iso: str) -> str:
    d = date.fromisoformat(str(date_iso)[:10])
    while closes(ref, d.isoformat()):
        d += timedelta(days=1)
    return d.isoformat()


def day_words(date_iso: str) -> str:
    d = date.fromisoformat(str(date_iso)[:10])
    return f"{DAYS_ES[d.weekday()]} {d.day} de {MONTHS_ES[d.month - 1]}"


def rule_words(ref: Dict[str, Any]) -> str:
    """«En La Rioja no se puede coger setas los lunes ni los martes, salvo festivos»."""
    days = " ni ".join(f"los {DAYS_ES[i]}" for i in ref["closed_weekdays"])  # lunes, martes… are the same in the plural
    return f"En {ref['region']} no se puede coger setas {days}, salvo festivos"

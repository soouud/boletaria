"""The official page where each permit is bought, opened as close to the form as a link can get.

Every permit of config/legal_refs*.json has a `permit_url` and a `permit_label`. Some portals also take the day in the link:
`permit_day_url`, where {noon} is noon UTC of that day. They only sell today and the next five days; for any other day, or for
a Monday or Tuesday in La Rioja, that link is an error page, and then the general one is given.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict
from urllib.parse import urlparse

from . import closed_days

DAYS_AHEAD = 5
BUY = "Sacar el permiso"


def _has_day_link(ref: Dict[str, Any], day: date, today: date) -> bool:
    # On a holiday Monday one may gather, but nobody has checked that the portal sells it: the general page tells
    closed = day.weekday() in (ref.get("closed_weekdays") or ())
    return bool(ref.get("permit_day_url")) and today <= day <= today + timedelta(days=DAYS_AHEAD) and not closed


def permit_link(ref: Dict[str, Any], date_iso: str, today: date) -> Dict[str, str]:
    """`permit_url` for that day and, if it is worth a button, its text in `permit_button`. Empty without a known permit."""
    url = str(ref.get("permit_url") or "")
    if not ref.get("permit_tokens") or not url.startswith("https://"):
        return {}
    text = str(ref.get("permit_label") or "").split(" — ")[0]
    day = date.fromisoformat(str(date_iso)[:10])
    if _has_day_link(ref, day, today):
        noon = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
        return {"permit_url": ref["permit_day_url"].format(noon=int(noon.timestamp())),
                "permit_button": f"{text} para el {closed_days.day_words(day.isoformat())}"}
    if text != BUY and urlparse(url).path in ("", "/"):
        return {"permit_url": url}  # a front page that says nothing about this permit
    return {"permit_url": url, "permit_button": text}

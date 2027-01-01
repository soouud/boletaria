"""The official page where each permit is bought, opened as close to the form as a link can get.

Every permit of config/legal_refs*.json has a `permit_url` and a `permit_label`. Some portals also take the day in the link:
`permit_day_url`, where {noon} is noon UTC of that day. They only sell today and the next five days; for any other day, or for
a Monday or Tuesday in La Rioja, that link is an error page, and then the general one is given.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import re
from typing import Any, Dict, List, Optional
import unicodedata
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
    day_tpl = str(ref.get("permit_day_url") or "")
    if _has_day_link(ref, day, today) and day_tpl.startswith("https://"):
        noon = datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc)
        return {"permit_url": day_tpl.format(noon=int(noon.timestamp())),
                "permit_button": f"{text} para el {closed_days.day_words(day.isoformat())}"}
    if text != BUY and urlparse(url).path in ("", "/"):
        return {"permit_url": url}  # a front page that says nothing about this permit
    return {"permit_url": url, "permit_button": text}


def permit_plan(ref: Dict[str, Any], date_iso: str, today: date) -> Optional[Dict[str, Any]]:
    """What the assistant of the app needs to help somebody get that permit for that day. None if it is not sold online.

    It never carries personal data: the name and the ID card stay in the phone, which is what fills in the official page."""
    link = permit_link(ref, date_iso, today)
    if not link.get("permit_button", "").startswith(BUY):
        return None
    note = str(ref.get("permit_note") or "")
    day = date.fromisoformat(str(date_iso)[:10])
    if closed_days.closes(ref, day.isoformat()):
        return None
    two_days = "€ dos días seguidos" in note and not re.search(r"€(?: por persona y día|/día| al día)", note)
    kilos = re.search(r"(\d+) kg", note)
    return {
        "coto": str(ref.get("municipality") or ""), "url": link["permit_url"], "button": link["permit_button"], "note": note,
        "date": day.isoformat(), "day_text": closed_days.day_words(day.isoformat()), "valid_to": (day + timedelta(days=int(two_days))).isoformat(),
        "quota_kg": int(kilos.group(1)) if kilos else None, "past": day < today,
    }


def plans_in(text: str, refs: Dict[str, Dict[str, Any]], date_iso: str, today: date, most: int = 3) -> List[Dict[str, Any]]:
    """The permits whose link an answer of the assistant gives, to put the button under it. With many cotos, none: it asks which town."""
    by_url: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for ref in refs.values():
        plan = permit_plan(ref, date_iso, today)
        if plan and re.search(re.escape(plan["url"]) + r"(?![\w/?&=-])", text):
            by_url.setdefault(plan["url"], {}).setdefault(plan["coto"], plan)
    plans: List[Dict[str, Any]] = []
    for cotos in by_url.values():  # two towns may sell on the same page: only those the answer names
        named = [plan for coto, plan in cotos.items() if coto in text]
        plans += named or list(cotos.values())[:1]
    # Where the permit of a neighbour is also valid, one button is enough: that of the neighbour
    valid_in = {str(r.get("municipality")): r.get("permit_tokens") or () for r in refs.values()}
    short = {p["coto"]: _plain(p["coto"].split(" (")[0]) for p in plans}
    plans = [p for p in plans if not any(o != p["coto"] and name in valid_in[p["coto"]] for o, name in short.items())]
    return plans if len(plans) <= most else []


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()

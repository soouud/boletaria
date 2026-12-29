"""What the chat remembers from the previous question: the place, the day and the options it offered.

The server keeps nothing. Every answer carries a small `memory` that the app stores with the conversation and sends back,
so a new conversation starts blank and several open ones do not mix. It comes from the client, hence untrusted: places
are looked up again in the official index and anything odd is dropped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import re
import time
from typing import Any, Dict, List, Optional

from . import places

MAX_AGE_S = 6 * 3600  # «mañana» means something else the next day

_HERE = re.compile(r"\b(alli|ahi|alla|(?:ese|esa|dicho|mismo|misma) (?:sitio|lugar|zona|monte|pueblo|punto|pinar|bosque|coto)|"
                   r"(?:sitio|lugar) (?:ese|mismo))\b")
_MAP_POINT = re.compile(r"\b(aqui|este punto|punto (?:marcado|seleccionado)|donde estoy|mi ubicacion)\b")
_ELSEWHERE = re.compile(r"\b(comarcas?|otros?|otras?|mejor(?:es)? (?:sitios?|ubicacion(?:es)?|puntos?|zonas?|sector(?:es)?|lugar(?:es)?)|"
                        r"donde|sectores|informe|resumen|recomiendas?|recomendacion|alternativas?|cualquier)\b")
_FOLLOW_UP = re.compile(r"^(?:vale |ok |bien |gracias |entonces |pues |ah )*(?:y|e|pero|tambien|entonces)\b")
_ORDINALS = {"primero": 0, "primera": 0, "segundo": 1, "segunda": 1, "tercero": 2, "tercera": 2, "cuarto": 3, "cuarta": 3, "quinto": 4,
             "quinta": 4}


@dataclass
class Memory:
    places: List[Dict[str, Any]] = field(default_factory=list)  # more than one: the user still has to choose
    alert: str = ""  # closed place («iruelas»)
    zone: str = ""
    species: str = ""  # resolved species from the last turn, for «¿y el domingo?»
    selected_species: str = ""  # species selected in the app back then
    intent: str = ""  # so «¿y el domingo?» after «el mejor sitio» still asks for the best spot
    spot: Optional[Dict[str, Any]] = None  # last recommended point, for «¿hace falta permiso allí?»
    day: Optional[date] = None
    start: Optional[date] = None
    end: Optional[date] = None
    selected: Optional[date] = None  # date shown in the app back then
    question: str = ""


def _ref(p: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(p[k]) for k in ("n", "k", "z", "m", "p") if p.get(k)}


def dump(mem: Memory) -> Dict[str, Any]:
    out: Dict[str, Any] = {"v": 1, "t": int(time.time()), "zone": mem.zone, "intent": mem.intent, "question": mem.question[:200]}
    if mem.species:
        out["species"] = mem.species[:40]
    if mem.selected_species:
        out["selected_species"] = mem.selected_species[:40]
    if mem.places:
        out["places"] = [_ref(p) for p in mem.places[:5]]
    if mem.alert:
        out["alert"] = mem.alert
    if mem.spot:
        out["spot"] = {k: mem.spot[k] for k in ("lon", "lat", "z", "m")}
    for key, value in (("day", mem.day), ("start", mem.start), ("end", mem.end), ("selected", mem.selected)):
        if value:
            out[key] = value.isoformat()
    return out


def load(raw: Any) -> Optional[Memory]:
    """Memory sent back by the app, or None if it is missing, too old or malformed."""
    if not isinstance(raw, dict) or raw.get("v") != 1:
        return None
    try:
        if not -300 <= time.time() - float(raw["t"]) <= MAX_AGE_S:
            return None
        refs = raw.get("places") or []
        found = [p for p in (places.lookup(r) for r in refs[:5] if isinstance(r, dict)) if p]
        days = {k: date.fromisoformat(raw[k]) if raw.get(k) else None for k in ("day", "start", "end", "selected")}
        return Memory(
            places=found, alert=str(raw.get("alert") or "")[:40], zone=str(raw.get("zone") or "")[:40],
            species=str(raw.get("species") or "")[:40],
            selected_species=str(raw.get("selected_species") or "")[:40],
            intent=str(raw.get("intent") or "")[:40], spot=_spot(raw.get("spot")), **days,
            question=str(raw.get("question") or "")[:200],
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _spot(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    lon, lat = float(raw["lon"]), float(raw["lat"])
    if not (-10 < lon < 5 and 35 < lat < 45):
        return None
    return {"n": "El punto que te recomendé", "k": "paraje", "z": str(raw["z"])[:40], "m": str(raw.get("m") or "")[:80],
            "lon": lon, "lat": lat, "r": 100.0}


def chosen_option(message: str, mem: Memory, zone_names: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """The place picked after «hay varios sitios llamados…»: by town, by comarca or by order («el segundo»)."""
    if len(mem.places) < 2:
        return None
    text = f" {places.norm_text(message)} "
    for word, i in _ORDINALS.items():
        if f" {word} " in text and i < len(mem.places):
            return mem.places[i]
    for attr in ("m", "p"):
        hits = [p for p in mem.places if p.get(attr) and f" {places.norm_text(p[attr])} " in text]
        if len(hits) == 1:
            return hits[0]
    hits = [p for p in mem.places if p.get("z") and places.norm_text(zone_names.get(p["z"], "-")) in text]
    return hits[0] if len(hits) == 1 else None


def is_follow_up(message: str) -> bool:
    """«¿Y el domingo?»"""
    return bool(_FOLLOW_UP.match(places.norm_text(message)))


def keeps_place(message: str) -> bool:
    """Whether a question that names no place is still about the previous one."""
    text = places.norm_text(message)
    return points_back(message) or not (_ELSEWHERE.search(text) or _MAP_POINT.search(text))


def points_back(message: str) -> bool:
    """«Allí», «ese sitio»."""
    return bool(_HERE.search(places.norm_text(message)))

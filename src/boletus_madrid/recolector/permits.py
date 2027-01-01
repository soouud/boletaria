"""Questions about the user's own permits: which ones they hold, until when, and whether one is valid somewhere else.

These answers never go through the language model: a wrong «yes» here is a fine.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any, Dict, List, Optional

from ..geo.legal_official import load_legal_refs
from . import dates
from .context_builder import _is_permit_valid_on_date, _permit_covers_official_coto, evaluate_permit_access
from .places import norm_text

MIN_SHARE = 3.0  # % of the woodland: less than that is the edge of the neighbour

_PAPER = r"(?:permisos?|licencias?|pases?|carnets?)"
_SAVE = re.compile(rf"\b(?:guard\w+|anad\w+|adjunt\w+|sub(?:ir|o|e)|met(?:er|o)|apunt\w+)\b.{{0,25}}\b{_PAPER}\b")
_WALLET = re.compile(
    rf"\b(?:que {_PAPER} tengo|caduca\w*|sigue (?:valiendo|vigente|en vigor)|tengo (?:algun |alguna |el |la |un |una |ya )?{_PAPER})\b"
    rf"|\b(?:vale|valen|valdria|sirve|sirven|serviria) mis? {_PAPER}\b"
    rf"|\bcon mis? {_PAPER} (?:puedo|podemos|me dejan|se puede|vale|valen|sirve|sirven)\b"
    rf"|\b(?:puedo|podemos) ir\b.{{0,45}}\bcon mis? {_PAPER}\b"
    rf"|^(?:\w+ ){{0,3}}mis? {_PAPER}$")  # «mis permisos» alone; «el mejor sitio con mis permisos» asks for a place
_BUY = re.compile(r"\b(?:sac\w+|compr\w+|consegu\w+|consig\w+|pedir|pido|tramit\w+|cuesta|cuestan|precio|vende\w*)\b")
_VALID = re.compile(rf"\b(?:vale|valen|valdria|sirve|sirven|serviria|con (?:el|la|mi|ese|esa|este|esta) {_PAPER})\b")
_IF_HOLD = re.compile(rf"\b(?:si )?tengo (?:el |la |un |una )?{_PAPER}\b")
_ASK_IF_HOLD = re.compile(r"\b(?:saber|dime|decir|ver|mirar|comprobar)\s+si\s+tengo\b")
_DEST_VERB = re.compile(
    r"\b(?:puedo|podemos|se puede|dejan|entrar|ir|recoger|coger|buscar|vale|valen|valdria|sirve|sirven|serviria)\b"
)
_WHOSE = re.compile(rf"\b{_PAPER} (?:de setas |micologic[oa] )?(?:de |del |para )(?:el |la |los |las )?(.+?)(?= (?:me|nos|se|puedo|podemos|vale|valen|sirve|sirven|en|a|al|para|tambien|y)\b|$)")
HOW_TO_SAVE = (
    "Pulsa el botón de abajo y sube el PDF o una foto, o escríbelo en «Cuenta», apartado «Permisos». Pon el nombre del coto como sale "
    "en el papel, el código y las fechas: con eso te digo si vale cada día y en cada sitio.")


def read(message: str) -> Optional[Dict[str, str]]:
    """What is being asked: {"kind": "covers" | "wallet" | "save", "permit": its name, "rest": the message without it}."""
    text = norm_text(message)
    has_valid = bool(_VALID.search(text))
    if has_valid or (_IF_HOLD.search(text) and not _ASK_IF_HOLD.search(text) and _DEST_VERB.search(text)):
        m = _WHOSE.search(text)
        if m and covered_by_name(m.group(1)):
            rest = f"{text[: m.start()]} {text[m.end():]}"
            if has_valid or _DEST_VERB.search(rest):
                return {"kind": "covers", "permit": m.group(1), "rest": rest}
    if _BUY.search(text):
        return None  # how to get one: the guide of each coto answers that
    for kind, words in (("save", _SAVE), ("wallet", _WALLET)):
        if words.search(text):
            return {"kind": kind, "permit": "", "rest": message}
    return None


def covered_by_name(name: str) -> List[str]:
    """Cotos of the map that a permit with this name authorizes."""
    paper = {"coto_name": name}
    return sorted({r["municipality"] for r in load_legal_refs().values() if r.get("permit_tokens") and _permit_covers_official_coto(paper, r["permit_tokens"])})


def _day(iso: str) -> str:
    return dates.long_date(date.fromisoformat(iso[:10]), weekday=False)


def _pct(v: float) -> str:
    return f"{v:.0f} %"


def _lifetime(p: Dict[str, Any], today: date) -> str:
    first, last = (str(p.get(k) or "")[:10] for k in ("valid_from", "valid_to"))
    if not last:
        return "no tiene fecha de caducidad apuntada: míralo en el papel"
    try:
        left = (date.fromisoformat(last) - today).days
        if left < 0:
            return f"**caducó el {_day(last)}**"
        if first and date.fromisoformat(first) > today:
            return f"vale del {_day(first)} al {_day(last)}"
        return f"vale hasta el {_day(last)}" + (" (**hoy es el último día**)" if left == 0 else " (**caduca mañana**)" if left == 1 else f" (quedan {left} días)" if left <= 30 else "")
    except ValueError:
        return "no entiendo sus fechas: corrígelas en «Cuenta»"


def wallet(permits: List[Dict[str, Any]], today: date, target_iso: str) -> str:
    real = [p for p in permits if not p.get("is_demo")]
    demo = len(permits) - len(real)
    lines = ["**Tus permisos**"]
    if not real:
        lines = [f"**No tienes ningún permiso guardado{', solo de demostración, que no valen en el monte' if demo else ''}.**",
                 f"- **Si ya tienes uno:** {HOW_TO_SAVE[:1].lower()}{HOW_TO_SAVE[1:]}",
                 "- **Si te falta:** dime el pueblo o el paraje y te digo de quién es el permiso, cuánto cuesta y dónde se saca."]
        return "\n".join(lines)
    for p in real:
        where = covered_by_name(f"{p.get('coto_name', '')} {p.get('municipality', '')}")
        ok, _ = _is_permit_valid_on_date(p, target_iso)
        lines.append(
            f"- **{p.get('coto_name')}** ({p.get('code') or 'sin código'}): {_lifetime(p, today)}. "
            + (f"Vale en los montes de: {', '.join(where)}. " if where else "Por el nombre no sé de qué coto es: escríbelo como sale en el papel. ")
            + ("" if target_iso[:10] == today.isoformat() else f"El {_day(target_iso)}, {'sí' if ok else '**no**'} vale."))
    lines.append("- **En el monte:** lleva el permiso original y el DNI. Lo que guardas aquí es una copia.")
    return "\n".join(lines)


def _cotos(acc: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [g for g in acc["groups"] if g["kind"] == "coto" and g["pct"] >= MIN_SHARE]


def _rest(acc: Dict[str, Any], alone: bool = False) -> str:
    """What happens in the woodland where no known coto gives the permit. `alone`: there is no coto at all."""
    s, out = acc["shares"], []
    if s["prohibido"] + s["otono"] >= MIN_SHARE:
        out.append(f"En el {_pct(s['prohibido'] + s['otono'])} del bosque está prohibido.")
    if s["sin_confirmar"] >= MIN_SHARE:
        out.append(f"En el {_pct(s['sin_confirmar'])} no está confirmado quién da el permiso: pregunta en el ayuntamiento antes de ir.")
    if s["sin_coto"] >= MIN_SHARE:
        rule = next((g["who"].split(" — ")[0].lower() for g in acc["groups"] if g["kind"] == "sin_coto" and g["who"]), "")
        where = "" if alone and s["sin_coto"] >= 95 else f"En el {_pct(s['sin_coto'])} no consta coto: "
        text = rule or "si es finca privada, pide permiso al dueño"
        out.append(f"{where}{text}." if where else f"{text[:1].upper()}{text[1:]}.")
    return " ".join(out)


def covers(name: str, place: str, acc: Dict[str, Any]) -> str:
    """«¿Me vale el permiso de A en B?»"""
    cotos, paper, title = _cotos(acc), {"coto_name": name}, covered_by_name(name)[0]
    good = [g for g in cotos if _permit_covers_official_coto(paper, g["info"]["permit_tokens"])]
    need = " y el de ".join(dict.fromkeys(g["who"] for g in cotos if g not in good))
    share = sum(g["pct"] for g in good)
    if good:
        head = f"**Sí: el permiso de {title} vale en {place}**, en el {_pct(share)} de su bosque." if share >= 60 else (
            f"**Solo en parte: el permiso de {title} vale en el {_pct(share)} del bosque de {place}.**")
        return " ".join(x for x in (head, f"En otra parte hace falta el de {need}." if need else "", _rest(acc)) if x)
    head = f"**No: el permiso de {title} no vale en {place}.**"
    return " ".join(x for x in (head, f"Allí hace falta el de {need}." if need else "", _rest(acc, alone=not need)) if x)


def held_for(place: str, acc: Dict[str, Any], permits: List[Dict[str, Any]], zone_id: str, zone_name: str, target_iso: str) -> str:
    """«¿Tengo permiso para B?»"""
    cotos = _cotos(acc)
    if not cotos:
        if acc["shares"]["sin_coto"] >= 90:
            return f"**No te hace falta permiso para {place}:** no consta ningún coto. {_rest(acc, alone=True)}"
        head = "Depende del punto" if acc["shares"]["sin_coto"] >= 50 else "No lo des por permitido"
        return f"**{head} en {place}.** {_rest(acc)}"  # closed, or nobody knows who gives it
    parts = []
    for g in cotos:
        res = evaluate_permit_access(g["info"], zone_id=zone_id, zone_name=zone_name, target_date_iso=target_iso, user_permits=permits)
        area = f"en los montes de {g['who']} ({_pct(g['pct'])} del bosque)"
        if res["status"] == "authorized":
            m = res["matching_permit"]
            parts.append(f"**Sí:** tu permiso «{m['coto_name']}» ({m['code']}) vale el {_day(target_iso)} {area}.")
        elif res["status"] == "permit_expired":
            matched = res.get("matching_permit")
            old = matched if isinstance(matched, dict) else next(
                (p for p in permits if _permit_covers_official_coto(p, g["info"]["permit_tokens"]) and not p.get("is_demo")),
                None,
            )
            if old is None:
                parts.append(f"**No para el {_day(target_iso)}:** tu permiso guardado está fuera de vigencia. Necesitas otro {area}.")
            else:
                why = str(old.get("reason") or "") or _is_permit_valid_on_date(old, target_iso)[1]
                iso = re.search(r"\d{4}-\d\d-\d\d", why)
                why = why.replace(iso.group(0), _day(iso.group(0))) if iso else why
                parts.append(f"**No para el {_day(target_iso)}:** tu permiso «{old.get('coto_name')}» ({old.get('code') or 'sin código'}) {why}. Necesitas otro {area}.")
        else:
            parts.append(f"**No tienes ninguno guardado** que valga {area}.")
    return " ".join([*parts, _rest(acc)]).rstrip()


def missing_cotos_for(
    acc: Dict[str, Any],
    permits: List[Dict[str, Any]],
    zone_id: str,
    zone_name: str,
    target_iso: str,
) -> List[str]:
    """Coto owners in `acc` NOT authorized by the user's saved permits on `target_iso`."""
    missing: List[str] = []
    for g in _cotos(acc):
        res = evaluate_permit_access(
            g["info"],
            zone_id=zone_id,
            zone_name=zone_name,
            target_date_iso=target_iso,
            user_permits=permits,
        )
        if res["status"] != "authorized":
            missing.append(g["who"])
    return missing

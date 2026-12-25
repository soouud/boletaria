"""Dates written in Spanish in a chat message: «mañana», «este sábado», «el 20 de octubre», «en julio», «en 10 días»…

Relative dates count from today, not from the date selected in the app: that is what people mean when they type them.
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import re
from typing import List, Optional, Tuple
import unicodedata
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # Python 3.8
    ZoneInfo = None  # type: ignore[assignment]
    ZoneInfoNotFoundError = Exception  # type: ignore[assignment,misc]

MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
WEEKDAYS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
_WEEKDAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_UNITS = ("un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce", "quince",
          "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidos", "veintitres", "veinticuatro",
          "veinticinco", "veintiseis", "veintisiete", "veintiocho", "veintinueve", "treinta", "treinta y uno")
_NUMBERS = {**{w: i for i, w in enumerate(_UNITS, start=1)}, "una": 1, "uno": 1, "primero": 1}
# Middle of each season, when «en otoño» is all we know
_SEASONS = {"primavera": ((3, 21), (6, 20), (5, 1)), "verano": ((6, 21), (9, 21), (8, 1)),
            "otono": ((9, 22), (12, 21), (10, 25)), "invierno": ((12, 22), (3, 20), (1, 31))}
_HOLIDAYS = {"puente del pilar": (10, 12), "dia del pilar": (10, 12), "puente de todos los santos": (11, 1), "todos los santos": (11, 1),
             "puente de los santos": (11, 1), "puente de noviembre": (11, 1), "puente de mayo": (5, 1),
             "puente de la constitucion": (12, 6), "puente de diciembre": (12, 6),
             "puente de la inmaculada": (12, 8), "nochebuena": (12, 24), "navidad": (12, 25), "nochevieja": (12, 31),
             "ano nuevo": (1, 1)}
_PAST = re.compile(r"\b(estaba|estuvo|hubo|habia|fue|fui|fuimos|llovio|nevo|helo|salio|salieron|cogi|cogimos|encontre|encontramos|era|paso|"
                   r"pasad[oa])\b")

_MONTH = r"(?:%s)" % "|".join((*MONTHS, "setiembre", r"(?:ene|feb|mar|abr|jun|jul|ago|sept?|oct|nov|dic)\b\.?"))
_NUM = r"(?:\d{1,2}|%s)" % "|".join(sorted(map(re.escape, _NUMBERS), key=len, reverse=True))
_YEAR = r"(?:\s*(?:de|del|,)?\s*(20\d\d))?"
_DAY = r"(?:(?:el|al|del|este|proximo|pasado|para|desde)\s+)*(?:(?:%s)\s*,?\s+)?(?:(?:el\s+)?dia\s+)?" % "|".join(WEEKDAYS)
_WD = "|".join(WEEKDAYS)
_NEXT = r"(?:\s+(que viene|proximo|siguiente|pasado))?"


@dataclass
class WrittenDate:
    day: date
    start: date
    end: date
    text: str  # what the user wrote
    rest: str  # the message without the date
    notes: List[str] = field(default_factory=list)

    @property
    def is_period(self) -> bool:
        return self.start != self.end


def _last_sunday_utc(year: int, month: int) -> datetime:
    last_day = monthrange(year, month)[1]
    d = date(year, month, last_day)
    d -= timedelta(days=(d.weekday() + 1) % 7)
    return datetime(d.year, d.month, d.day, 1, 0, tzinfo=timezone.utc)


def _madrid_date_fallback() -> date:
    """EU/Spain DST-aware Europe/Madrid date when zoneinfo/tzdata is unavailable (Py 3.8 or slim Docker)."""
    now_utc = datetime.now(timezone.utc)
    dst = _last_sunday_utc(now_utc.year, 3) <= now_utc < _last_sunday_utc(now_utc.year, 10)
    return (now_utc + timedelta(hours=2 if dst else 1)).date()


def today_madrid() -> date:
    if ZoneInfo is not None:
        try:
            return datetime.now(ZoneInfo("Europe/Madrid")).date()
        except ZoneInfoNotFoundError:  # server without time zone data
            pass
    return _madrid_date_fallback()


def long_date(d: date, weekday: bool = True) -> str:
    text = f"{d.day} de {MONTHS[d.month - 1]} de {d.year}"
    return f"{_WEEKDAYS_ES[d.weekday()]} {text}" if weekday else text


def _fold(s: str) -> str:
    """Lowercase without accents and with the same length, so positions match the NFC text."""
    s = unicodedata.normalize("NFC", s)
    return "".join((unicodedata.normalize("NFKD", ch)[:1] or " ").lower()[:1] or " " for ch in s)


def _number(s: str) -> int:
    return int(s) if s.isdigit() else _NUMBERS[s]


def _month(s: str) -> int:
    return 9 if s.startswith("set") else next(i for i, m in enumerate(MONTHS, start=1) if m.startswith(s.rstrip(".")[:3]))


def _year_for(month: int, day: int, today: date, selected: date, past: bool) -> int:
    """Year of a day written without it: the next one, or the last one when the question is about the past."""
    if selected != today and selected.month == month and not past:
        return selected.year  # already looking at that month in the app
    this_year = (month, day) >= (today.month, today.day)
    return today.year - this_year if past and (month, day) != (today.month, today.day) else today.year + (not this_year)


def _period(start: date, end: date, day: date) -> Tuple[date, date, date]:
    return day, start, end


def _match(t: str, today: date, selected: date, previous: Optional[date] = None) -> Optional[Tuple[re.Match, Tuple[date, date, date], bool]]:
    """(match, (day, start, end), whether the year was guessed). Raises ValueError for days that do not exist."""
    past = bool(_PAST.search(t))
    if previous:
        hit = _match_after(t, today, previous)
        if hit:
            return hit

    m = re.search(r"\b(?:el\s+)?(20\d\d)-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        d = date(int(m[1]), int(m[2]), int(m[3]))
        return m, (d, d, d), False

    # del 10 al 15 de octubre · 10 y 11 de octubre
    m = re.search(rf"\b(?:del?\s+|entre\s+)?(?:el\s+)?({_NUM})\s+(al|a|hasta el|y el|y|o el|o)\s+({_NUM})\s+de\s+({_MONTH}){_YEAR}", t)
    if m:
        mo, a, b = _month(m[4]), _number(m[1]), _number(m[3])
        y = int(m[5]) if m[5] else _year_for(mo, b, today, selected, past)
        start, end = date(y, mo, a), date(y, mo, b)
        if start <= end:
            return m, (start, start, end), not m[5]

    m = re.search(rf"\b{_DAY}({_NUM})\s*(?:de\s+)?({_MONTH})\b{_YEAR}", t)
    if m:
        mo, dd = _month(m[2]), _number(m[1])
        y = int(m[3]) if m[3] else _year_for(mo, dd, today, selected, past)
        if (mo, dd) == (2, 29) and not m[3]:
            while monthrange(y, 2)[1] < 29:
                y += 1
        d = date(y, mo, dd)
        return m, (d, d, d), not m[3]

    # 20/10 · 20-10-2026 · 20.10.26. Without a year it needs something before it: «10/10» may be a score
    m = re.search(rf"\b{_DAY}(\d{{1,2}})([/.-])(\d{{1,2}})\2(20\d\d|\d\d)\b", t) or \
        re.search(r"\b(?:el|al|dia|para el|del)\s+(\d{1,2})(/)(\d{1,2})\b(?!/)", t)
    if m:
        dd, mo = int(m[1]), int(m[3])
        explicit = m.re.groups == 4
        y = (int(m[4]) + (2000 if len(m[4]) == 2 else 0)) if explicit else _year_for(mo, dd, today, selected, past) if 1 <= mo <= 12 else today.year
        d = date(y, mo, dd)
        return m, (d, d, d), not explicit

    for name in sorted(_HOLIDAYS, key=len, reverse=True):
        m = re.search(rf"\b(?:(?:el|en|por|la|dia de|este)\s+)*{name}\b{_YEAR}", t)
        if m:
            mo, dd = _HOLIDAYS[name]
            d = date(int(m[1]) if m[1] else _year_for(mo, dd, today, selected, past), mo, dd)
            return m, (d, d, d), not m[1]

    m = re.search(r"\b(?:en|dentro de|de aqui a)\s+(?:unos\s+|unas\s+)?(\d{1,2}|%s)\s+(dias?|semanas?|mes(?:es)?)\b" % "|".join(_NUMBERS), t)
    if m:
        n = _number(m[1])
        d = _add_months(today, n) if m[2].startswith("mes") else today + timedelta(days=n * (7 if m[2].startswith("sem") else 1))
        return m, (d, d, d), False
    m = re.search(r"\bhace\s+(?:unos\s+|unas\s+)?(\d{1,2}|%s)\s+(dias?|semanas?|mes(?:es)?)\b" % "|".join(_NUMBERS), t)
    if m:
        n = _number(m[1])
        d = _add_months(today, -n) if m[2].startswith("mes") else today - timedelta(days=n * (7 if m[2].startswith("sem") else 1))
        return m, (d, d, d), False

    # Weekend
    wk = r"(?:fin(?:es)? de semana|finde)"
    m = re.search(rf"\b(?:(?:el|este|al)\s+)*(?:(proximo|siguiente|pasado)\s+)?{wk}{_NEXT}\b", t)
    if m and "fines" not in m[0]:
        which = m[1] or m[2]
        sat = today + timedelta(days=5 - today.weekday()) if today.weekday() <= 5 else today - timedelta(days=1)
        if which == "pasado":
            sat -= timedelta(days=7)
        elif which and today.weekday() >= 5:
            sat += timedelta(days=7)
        sun = sat + timedelta(days=1)
        return m, _period(sat, sun, sun if sat < today <= sun else sat), False

    m = re.search(rf"\b(?:(?:el|este|al|para el)\s+)*(?:(proximo|siguiente|pasado)\s+)?({_WD})\b{_NEXT}(?:\s+(?:y|o)\s+(?:el\s+)?(?:{_WD})\b)?", t)
    if m and not re.search(r"\b(los|todos los|santo)\s+$", t[:m.start()]) and not re.search(r"\b(los|santo)\s", m[0]):
        which, wd = m[1] or m[3], WEEKDAYS.index(m[2])
        ahead = (wd - today.weekday()) % 7
        if which == "pasado" or not which and past:
            ahead = ahead - 7
        elif which and ahead == 0:
            ahead = 7
        d = today + timedelta(days=ahead)
        both = re.search(rf"(?:y|o)\s+(?:el\s+)?({_WD})$", m[0])
        end = d + timedelta(days=(WEEKDAYS.index(both[1]) - wd) % 7) if both else d
        return m, (d, d, end), False

    # Longest first: «pasado mañana» before «mañana». «Por la mañana» is a time of day, not a date
    for pat, off in ((r"pasado\s+manana", 2), (r"antes\s+de\s+ayer|anteayer|antier", -2),
                     (r"(?<!la )(?<!las )(?<!esta )(?<!una )(?<!cada )(?<!media )manana", 1), (r"ayer", -1),
                     (r"hoy(?:\s+mismo)?|esta\s+(?:misma\s+)?(?:tarde|noche|manana)|ahora(?:\s+mismo)?", 0)):
        m = re.search(rf"\b(?:{pat})\b", t)
        if m:
            d = today + timedelta(days=off)
            return m, (d, d, d), False

    m = re.search(rf"\b(?:(?:la|esta)\s+)?(?:(proxima|siguiente|pasada)\s+)?semana(?:\s+(que viene|proxima|siguiente|pasada))?\b", t)
    if m and (m[1] or m[2] or m[0].startswith("esta")):
        which = m[1] or m[2]
        mon = today - timedelta(days=today.weekday()) + timedelta(days=0 if not which else -7 if which == "pasada" else 7)
        sun = mon + timedelta(days=6)
        return m, (_period(mon, sun, mon + timedelta(days=5)) if which else _period(today, sun, today)), False

    m = re.search(r"\b(?:el|este)\s+(?:(proximo|pasado)\s+)?mes(?:\s+(que viene|proximo|pasado))?\b", t)
    if m:
        which = m[1] or m[2]
        ref = _add_months(today.replace(day=1), 0 if not which else -1 if which == "pasado" else 1)
        end = ref.replace(day=monthrange(ref.year, ref.month)[1])
        return m, (_period(ref, end, ref.replace(day=15)) if which else _period(today, end, today)), False

    m = re.search(rf"\b(?:(?:en|a|para|durante|por|de|este|mes|del|el|todo|proximo|pasado)\s+)*(?:(principios?|primeros|mediados?|finales?|fin(?:es)?|ultimos)\s+de\s+)?"
                  rf"({'|'.join((*MONTHS, 'setiembre'))})(?:\s+(pasad[oa]))?\b{_YEAR}", t)
    if m:
        mo, part, month_past = _month(m[2]), m[1] or "", bool(m[3]) or bool(re.search(r"\bpasad[oa]\b", m[0]))
        first = part.startswith(("princ", "prim"))
        last = part.startswith(("fin", "ult"))
        if m[4]:
            y = int(m[4])
        elif mo == today.month and not part:
            y = today.year - 1 if month_past else today.year
        else:
            y = _year_for(mo, 10 if first else 31 if last or not part else 20, today, selected, past or month_past)
        n = monthrange(y, mo)[1]
        a, b, mid = (1, 10, 5) if first else (21, n, 25) if last else (11, 20, 15) if part else (1, n, 15)
        start, end, day = date(y, mo, a), date(y, mo, b), date(y, mo, mid)
        if start <= today <= end:
            if past or month_past:
                end, day = today, min(day, today)
            else:
                start = day = today
        return m, _period(start, end, day), not m[4]

    m = re.search(rf"\b(?:(?:en|este|esta|el|la|para|durante|proximo|proxima|pasado|pasada)\s+)+({'|'.join(_SEASONS)})(?:\s+(pasad[oa]))?{_YEAR}\b", t)
    if m:
        (sm, sd), (em, ed), (mm, md) = _SEASONS[m[1]]
        season_past = past or bool(m[2]) or bool(re.search(r"\bpasad[oa]\b", m[0]))
        y = int(m[3]) if m[3] else today.year
        if m[3]:
            years = (y,)
        elif season_past:
            years = (y, y - 1, y - 2)
        else:
            years = (y - 1, y, y + 1)
        for yy in years:
            start = date(yy, sm, sd)
            end = date(yy + (em < sm), em, ed)
            day = date(yy + (mm < sm), mm, md)
            if m[3]:
                return m, _period(max(start, today) if start <= today <= end else start, end, today if start <= today <= end else day), False
            if season_past:
                if end < today or (start <= today <= end and not (m[2] or re.search(r"\bpasad[oa]\b", m[0]))):
                    return m, _period(start, min(end, today), min(day, today)), True
            elif end >= today:
                return m, _period(max(start, today) if start <= today <= end else start, end, today if start <= today <= end else day), True
    return None


def _match_after(t: str, today: date, previous: date) -> Optional[Tuple[re.Match, Tuple[date, date, date], bool]]:
    """Dates that only make sense after a previous one: «al día siguiente», «¿y el 25?», «¿y el año que viene?»."""
    d = None
    m = re.search(r"\b(?:(?:el|al)\s+)?dia\s+(siguiente|despues|anterior|antes|previo)\b", t)
    if m:
        d = previous + timedelta(days=1 if m[1] in ("siguiente", "despues") else -1)
    if d is None:
        m = re.search(r"\b(?:(una|dos|tres|\d{1,2})\s+(dias?|semanas?)|la\s+(semana))\s+(despues|siguiente|mas tarde|antes|anterior)\b", t)
        if m:
            days = (_number(m[1]) if m[1] else 1) * (1 if (m[2] or "").startswith("dia") else 7)
            d = previous + timedelta(days=-days if m[4].startswith("ant") else days)
    if d is None:
        m = re.search(r"\b(?:el\s+)?(?:(proximo)\s+ano|ano\s+(que viene|siguiente|proximo|pasado|anterior))\b", t)
        if m:
            d = _add_months(previous, -12 if m[2] in ("pasado", "anterior") else 12)
    if d is None:
        # A bare day belongs to the month being discussed. Not a quantity: «el 25 %», «el 5 de marzo»
        m = re.search(r"\b(?:el|dia|para el)\s+(\d{1,2})\b(?!\s*(?:%|[/.,-]\d|de\b|del\b|al?\b|y el\b|o el\b|km|kg|kilos|m\b|mm|euros|€))", t)
        if m:
            d = previous.replace(day=int(m[1]))
    if d is None and re.match(r"\W*(?:y|e|pero|entonces)\b", t) and previous > today + timedelta(days=7):
        # Talking about a far day, «¿y el domingo?» is the Sunday after it, not the next one from today
        m = re.search(rf"\b(?:el|para el)\s+({_WD})\b(?!\s+(?:que viene|proximo|siguiente|pasado|\d))", t)
        if m:
            d = previous + timedelta(days=(WEEKDAYS.index(m[1]) - previous.weekday()) % 7 or 7)
    return (m, (d, d, d), False) if d else None


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, monthrange(y, m + 1)[1]))


def find_date(message: str, selected: date, today: Optional[date] = None, previous: Optional[date] = None) -> Optional[WrittenDate]:
    """First date written in the message, or None. `selected` is the date chosen in the app; `previous`, that of the last question."""
    today = today or today_madrid()
    message = unicodedata.normalize("NFC", message)
    folded = _fold(message)
    try:
        hit = _match(folded, today, selected, previous)
    except ValueError:
        return WrittenDate(selected, selected, selected, "", message,
                           [f"esa fecha no existe en el calendario, así que respondo para el {long_date(selected)}."])
    if hit is None:
        return None
    m, (day, start, end), guessed = hit
    text = message[m.start():m.end()].strip(" ,")
    rest = f"{message[:m.start()]} , {message[m.end():]}"
    if not today.year - 10 <= day.year <= today.year + 2:
        return WrittenDate(selected, selected, selected, "", rest,
                           [f"no tengo datos para {day.year}, así que respondo para el {long_date(selected)}."])
    out = WrittenDate(day, start, end, text, rest)
    if out.is_period:
        out.notes.append(f"entiendo «{text}» como {_span(start, end)}; he mirado el {long_date(day)}.")
    elif guessed and day.year != today.year:
        out.notes.append(f"no has puesto el año, así que entiendo el {long_date(day)}.")
    other = _another(_fold(rest), today, selected, day)
    if other:
        out.notes.append(f"has escrito varias fechas: respondo para el {long_date(day)}. Pregúntame por la otra aparte.")
    return out


def _span(start: date, end: date) -> str:
    if start.day == 1 and end == start.replace(day=monthrange(start.year, start.month)[1]):
        return f"todo {MONTHS[start.month - 1]} de {start.year}"
    if (start.year, start.month) == (end.year, end.month):
        return f"del {start.day} al {long_date(end, False)}"
    return f"del {long_date(start, False)} al {long_date(end, False)}"


def _another(rest: str, today: date, selected: date, day: date) -> bool:
    try:
        hit = _match(rest, today, selected)
    except ValueError:
        return False
    return hit is not None and hit[1][0] != day

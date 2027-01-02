"""Places the chat understands: finds the place named in a question and reads its legal and fire status from the maps.

The index (config/places.json + data/zones/*/places.npz) comes from scripts/build_places.py and only says WHERE each
place is. What is allowed there is read from the engine on every question, so it always agrees with the map.
"""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import unicodedata

import numpy as np

from ..config import CONFIG_DIR, DATA_DIR, load_zones_config
from ..geo.crs import wgs84_to_utm30n
from ..geo.io import GridSpec
from .species_nlp import SPECIES_STOPWORDS

PLACES_PATH = CONFIG_DIR / "places.json"
ADDED_PLACES_PATH = CONFIG_DIR / "places_added.json"  # scripts/build_zone.py
POINT_RADIUS_M = 600.0
SAME_PLACE_KM = 3.0

_ARTICLES = ("el", "la", "los", "las")
_LINKS = {"de", "del", "y", "a", "en", "al", *_ARTICLES}
_DROPPED = {"de", "del", *_ARTICLES}  # left out of the keys: «castañar del Tiemblo» = «castañar de El Tiemblo»
# After these, even an everyday word names a place: «Puerto de Cotos», «Laguna Negra»
_NAMING = {"puerto", "laguna", "embalse", "pico", "hayedo"}
_ALIASES = {"Real Sitio de San Ildefonso": ("la granja", "san ildefonso")}
# Leading words people drop: «la Morcuera» for «Puerto de la Morcuera». Lower rank wins when several share a name.
_GENERIC_RANK = {"puerto": 1, "pico": 2, "alto": 2, "laguna": 2, "embalse": 2, "pinar": 3, "pinares": 3, "valle": 3,
                 "sierra": 3, "abedular": 3, "castanar": 3, "hayedo": 3, "robledal": 3, "macizo": 3, "monte": 3,
                 "altos": 4, "lagunas": 4, "penas": 4}
_KIND_RANK = {"municipio": 0, "fuera": 1, "monte": 2, "agua": 2, "paraje": 2}
# Everyday words that also happen to be place names: alone they never identify a place
_COMMON = set("""
abajo abierto abril agosto agua aguas aldea alta altas alto altos amigo ano aqui area arriba arroyo barranco barrera bajo
baja bien boleto boletos boletus bosque bosques buena buenas bueno buenos cabeza cabana cabanas calor campo campos carnet
casa casas castanar castano castanos cerca cerrada cerrado cerro cesta cima ciudad clima coger collado colmenar comarca
comer comida condiciones coto cotos cruz cuerda cuesta cueva cuevas cumbre dehesa dehesas dehesilla deporte dia dias
diciembre dinero domingo dos encina encinar encinas enero ermita erial escuela especie espinar este estacion familia favor
febrero fecha fin finca foto fresno fresnos frio fuente fuentes fuego grande grandes gracias helada helechos hoja hongo
hongos hora hoy hoya hoyo huerta huerto incendio informe invierno jara jaral jueves julio junio ladera laguna lagunas
lluvia lluvias llano llanos loma lomas lunes luna lugar luz madrid majada manana mapa martes marzo mata mayo mejor mesa
miercoles minimo mirador mochila molino momento montana monte montes muela nava navas navaja negra negro nieve nino ninos
niscalo niscalos noche norma normas norte noviembre nuevo octubre oeste olmo otono parque parte paso pena penas pequeno
permiso permisos perro perros pico piedra pino pinos pinar pinares plaza pozo pozos prado prados prevision primavera
puente puerto pueblo raso refugio regalo rey rio riscos risco robledal robledo roble robles rocio sabado salida santo sector
sendero seta setas setal sierra sitio sol solana sombra suelo suerte sur tarde temporada tierra tiempo todo torre tres
umbria valle valles vega verano verde viernes viento vina vinas vista vuelta zona zonas soria segovia avila burgos rioja castilla
leon espana guadarrama gredos urbion edulis aereus pinophilus reticulatus boletaria boletaculo recolector studio llano cano
arenal blanca blanco calva canto carril chico cogote conejo corona cruces cubo cuento cuervo data diente disco era eras
fallo gorda hondo horno isla joya ladron lomo llega llana macho madre mala manga mayor medica mira molar muelle muerto oso
pago pala parra pasada peces pedro pez pilas puerta reina rojo rosa puntas raya razon rodeo retama rasos nido nogal enebro
espino brezal concha carmen belen martin canada canal cantos cercas cerco cubito enebral jaras matas presa rincon
primero quemado quemados siete tercio laderas abiertas cerradas corta cumbres cabezas barrancos raices estrella umbrias
verdes picos cerquilla cancho canchos hueco hoyos barca corral corrales cercado chaparral charco chorrera chorro mina minas tejar venta
""".split()) | set(SPECIES_STOPWORDS)
_STOPWORDS = _COMMON
_BEFORE = {"a", "al", "en", "de", "del", "por", "hacia", "hasta", "desde", "cerca", "ir", "voy", "vamos", "sobre", "para",
           "esta", "tal", "subir", "visitar"}
_UNKNOWN = re.compile(r"\b(?:a|al|en|por|hacia|hasta|cerca de|cerca del)\s+((?:(?:el|la|los|las)\s+)?"
                      r"[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+(?:(?:de|del|la|las|los|el)\s+)*[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)*)")


_NOT_A_SPOT = {"madrid", "castilla", "leon", "espana", "guadarrama", "boletaria", "boletaculo", "recolector", "aemet", "internet"}
_NOT_A_SPOT_PHRASES = {"semana santa", "parque nacional", "parque natural", "reserva natural", "reserva de la biosfera"}
# Exact place names whose words appear in _COMMON, kept explicitly so key towns are never dropped
_KEEP_EXACT = {"el espinar", "el arenal", "navas del rey", "guadarrama", "san rafael"}


def norm_text(s: str) -> str:
    txt = unicodedata.normalize("NFKD", str(s or "").lower())
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _specific(words: List[str]) -> bool:
    return any(w not in _COMMON and w not in _LINKS and len(w) > 2 for w in words)


def core_key(name: str) -> str:
    """Search key of a name, or '' if it is only everyday words («El Pinar», «La Dehesa»)."""
    norm = norm_text(name)
    words = [w for w in norm.split() if w not in _DROPPED]
    if norm in _KEEP_EXACT:
        return " ".join(words)
    return " ".join(words) if _specific(words) or (len(words) > 1 and words[0] in _NAMING) else ""


_GENERIC_HEADS = set(_GENERIC_RANK) | _NAMING | {"canon", "bosque", "rio", "fuente", "cueva", "puente", "pueblo"}


def _short_keys(p: Dict[str, Any], key: str) -> List[Tuple[str, int]]:
    """Shorter ways to say a name, with a penalty: «morcuera», «san leonardo», «la granja»."""
    if p["k"] in ("municipio", "fuera"):
        head = re.split(r" (?:de|del) ", norm_text(p["n"]))[0]
        # Never turn «Hayedo de Tejera Negra» -> «hayedo» or «Cañón del Río Lobos» -> «canon»
        heads = () if head in _GENERIC_HEADS else (head,)
        return [(k, 5) for k in map(core_key, (*heads, *_ALIASES.get(p["n"], ()))) if k and k != key]
    words = key.split()
    rest = words[1:]
    if set(rest) <= {*_PROVINCES, "la"}:  # «Pico la Rioja» keeps its full name: «La Rioja» alone is the province
        return []
    return [(" ".join(rest), _GENERIC_RANK[words[0]])] if words[0] in _GENERIC_RANK and _specific(rest) else []


@lru_cache(maxsize=1)
def _index() -> Tuple[Dict[str, List[Tuple[int, Dict[str, Any]]]], int]:
    idx: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
    shown = load_zones_config()  # the comarcas still hidden are on file, but nobody should be sent there
    for path in (PLACES_PATH, ADDED_PLACES_PATH):
        if not path.exists():
            continue
        for p in json.loads(path.read_text(encoding="utf-8"))["lugares"]:
            key = core_key(p["n"])
            if key and (path is PLACES_PATH or p["z"] in shown):
                rank = 10 * _KIND_RANK[p["k"]]
                for k, extra in ((key, 0), *_short_keys(p, key)):
                    idx.setdefault(k, []).append((rank + extra, p))
    return idx, max((k.count(" ") + 1 for k in idx), default=0)


def find_places(message: str, active_zone: str, ignore: Tuple[str, ...] = ()) -> List[Dict[str, Any]]:
    """Places named in the message, best first. More than one means the name is ambiguous.

    `ignore` holds phrases that name a whole comarca, not a place inside it.
    """
    idx, longest = _index()
    text = f" {norm_text(message)} "
    for phrase in sorted(map(norm_text, ignore), key=len, reverse=True):
        if phrase:
            text = text.replace(f" {phrase} ", " | ")
    raw = text.split()
    pos = [i for i, w in enumerate(raw) if w not in _DROPPED]
    words = [raw[i] for i in pos]
    capital = {norm_text(w) for w in re.findall(r"(?:^|(?<=[\s¿¡(«\"]))[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+", message)}

    for size in range(min(longest, len(words)), 0, -1):
        for i in range(len(words) - size + 1):
            key = " ".join(words[i:i + size])
            if key not in idx:
                continue
            if key == "guadarrama" and pos[i] > 0:
                prev_toks = raw[:pos[i]]
                if prev_toks[-1] in ("de", "del") and len(prev_toks) >= 2 and prev_toks[-2] in ("sierra", "parque"):
                    continue
            if size == 1 and len(words) > 2:
                before = raw[:pos[i]]
                while before and before[-1] in _ARTICLES:
                    before.pop()
                if not (before and before[-1] in _BEFORE) and key not in capital:
                    continue
            return _choose(idx[key], active_zone)
    return []


def lookup(ref: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Place of the index with the same name, kind, comarca and town as a reference kept by the chat."""
    return next((p for _, p in _index()[0].get(core_key(str(ref.get("n") or "")), ())
                 if all(str(p.get(k) or "") == str(ref.get(k) or "") for k in ("n", "k", "z", "m", "p"))), None)


def _choose(hits: List[Tuple[int, Dict[str, Any]]], active_zone: str) -> List[Dict[str, Any]]:
    # A municipality beats any spot that shares its name; then, whatever is in the comarca on screen
    pool = [h for h in hits if h[0] < 10] or [h for h in hits if h[0] < 20 and h[0] % 10 == 0] or hits
    pool = [h for h in pool if h[1].get("z") == active_zone] or pool
    if pool[0][0] < 10 and pool[0][0] % 10 and not all(h[0] % 10 for h in pool):
        pool = [h for h in pool if h[0] % 10 == 0]
    pool = sorted(pool, key=lambda h: (h[0], -h[1].get("part", 0)))
    exact = [h for h in pool if h[0] % 10 == 0] or pool
    out: List[Dict[str, Any]] = []
    for _, p in exact:
        if not any(_same(p, q) for q in out):
            out.append(p)
    if len(out) > 1:
        # «La Fuenfría» of Cercedilla has a pass, a valley and a pinewood named after it: that is the one people mean
        fame = [sum(_same(p, h[1]) or bool(p.get("m")) and p.get("m") == h[1].get("m") for h in hits) for p in out]
        top = max(range(len(out)), key=fame.__getitem__)
        if fame[top] >= 3 and all(fame[top] >= 3 * f for i, f in enumerate(fame) if i != top):
            return [out[top]]
    return out


def _same(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if a["k"] == b["k"] in ("municipio", "fuera"):
        return a["n"] == b["n"] and a["p"] == b["p"]
    if "lon" in a and "lon" in b:
        dx = (a["lon"] - b["lon"]) * 84.0
        dy = (a["lat"] - b["lat"]) * 111.0
        return dx * dx + dy * dy <= SAME_PLACE_KM ** 2
    return bool(a.get("m")) and a.get("m") == b.get("m") and "p" not in a and "p" not in b


def unknown_place(message: str) -> Optional[str]:
    """A proper name after «a/en/por…» that is in no index: better to say so than to answer about something else."""
    for m in _UNKNOWN.finditer(message):
        words = norm_text(m.group(1)).split()
        no_art = " ".join(words[1:] if words and words[0] in _ARTICLES else words)
        if no_art in _NOT_A_SPOT_PHRASES or no_art in _PROVINCES:
            continue
        if not _NOT_A_SPOT & set(words) and (_specific(words) or sum(w[:1].isupper() for w in m.group(1).split()[1:]) >= 1):
            return m.group(1)
    return None


@lru_cache(maxsize=16)
def _areas(path: Path) -> Dict[str, np.ndarray]:
    with np.load(path) as f:
        return {k: f[k] for k in f.files}


def place_mask(engine: Any, place: Dict[str, Any]) -> np.ndarray:
    """Cells of a place: its real outline when there is one, otherwise a circle around the point."""
    g = engine.grid
    if "c" in place:
        zdir = DATA_DIR / "zones" / place["z"]
        area = _areas(zdir / "places.npz")[place["k"]] == place["c"]
        if area.shape == (g.height, g.width):
            return area
        # Engine built at another resolution: take the nearest cell of the official grid
        meta = json.loads((zdir / "grid_meta.json").read_text(encoding="utf-8"))
        src = GridSpec(**{k: meta[k] for k in GridSpec.__dataclass_fields__})
        rr, cc = (np.rint(v).astype(int) for v in src.xy_to_rowcol(*g.meshgrid_xy()))
        ok = (rr >= 0) & (rr < src.height) & (cc >= 0) & (cc < src.width)
        return ok & area[np.clip(rr, 0, src.height - 1), np.clip(cc, 0, src.width - 1)]
    x, y = wgs84_to_utm30n(place["lon"], place["lat"])
    r0, c0 = g.xy_to_rowcol(x, y)
    rr, cc = np.ogrid[0:g.height, 0:g.width]
    return ((rr - float(r0)) ** 2 + (cc - float(c0)) ** 2) * g.resolution_m ** 2 <= place.get("r", POINT_RADIUS_M) ** 2


def access_summary(engine: Any, mask: np.ndarray, date_iso: str) -> Dict[str, Any]:
    """What the maps say about a set of cells on a date: share burnt, and share of each legal situation in its woodland."""
    total = int(mask.sum())
    burnt = mask & (engine.static["fire_year"] > 0) if "fire_year" in engine.static else np.zeros_like(mask)
    wood = mask & (engine.static["host_id"] > 0.5)
    base = wood if wood.sum() >= max(10, 0.02 * total) else mask
    # The permits of the place, as on any other day; whether that day of the week is closed goes apart, in `closed`
    legal = engine.legal_grid(date_iso, weekly=False)
    closed = base & (legal != 0) & (engine.legal_grid(date_iso) == 0)
    code = np.rint(engine.static["legal_ref"]).astype(np.int64) if "legal_ref" in engine.static else np.zeros_like(legal)
    groups: Dict[Tuple[str, str], Dict[str, Any]] = {}
    pairs, first, counts = np.unique(code[base] * 10 + legal[base], return_index=True, return_counts=True)
    cells = np.flatnonzero(base)
    for pos, n in zip(first, counts):
        info = engine.legal_info(*map(int, np.unravel_index(cells[pos], mask.shape)), date_iso, weekly=False)
        if info["zone_id"] == 0:
            kind = "otono" if info.get("autumn_only") else "prohibido"
        elif info["zone_id"] == 1:
            kind = "sin_confirmar" if info.get("permit_tokens") == [] else "coto"
        else:
            kind = "sin_coto"
        free = kind == "sin_coto" and str(info.get("label")).startswith("Libre")  # a regional rule with its own limits
        who = info["label"] if kind == "prohibido" or free else "" if kind in ("otono", "sin_coto") else str(info.get("municipality") or "")
        grp = groups.setdefault((kind, who), {"kind": kind, "who": who, "cells": 0, "info": info})
        grp["cells"] += int(n)
    size = max(1, int(base.sum()))
    rows = sorted(({**g, "pct": 100.0 * g["cells"] / size} for g in groups.values()), key=lambda g: -g["pct"])
    shares = {k: sum(r["pct"] for r in rows if r["kind"] == k)
              for k in ("prohibido", "otono", "coto", "sin_confirmar", "sin_coto")}
    return {"groups": rows, "shares": shares, "burnt_pct": 100.0 * float(burnt.sum()) / max(1, total),
            "wooded": base is wood, "cells": total, "closed_pct": 100.0 * float(closed.sum()) / size,
            "closed": engine.closed_day(date_iso) if closed.sum() >= 0.5 * size else None}


# How people name a whole comarca, besides its official name
_ZONE_WORDS = {
    "sierra_oeste": ("sierra oeste",), "sierra_rincon": ("sierra del rincon",), "avila_gredos": ("gredos",),
    "soria_urbion": ("pinares de urbion", "urbion"), "soria_pinar_grande": ("pinar grande", "montes de soria"),
    "segovia_montes": ("montes de segovia",), "alto_guadarrama": ("alto guadarrama",),
    "guadarrama_lozoya": ("valle del lozoya", "valle de lozoya"),
    "cantalojas_galve": ("sierra de ayllon", "ayllon"), "burgos_pinares": ("pinares burgos", "pinares de burgos"),
    "rioja_cameros": ("cameros", "sierra de cameros", "cebollera", "sierra de cebollera", "sierra cebollera"),
    "teruel_albarracin": ("albarracin", "montes universales"),
}


def zone_phrases(zones_cfg: Dict[str, Any]) -> Dict[str, Tuple[str, ...]]:
    return {z: (*(norm_text(getattr(c, a, "") or "") for a in ("name", "short_name")), *_ZONE_WORDS.get(z, ()))
            for z, c in zones_cfg.items()}


def find_zone(message: str, phrases: Dict[str, Tuple[str, ...]]) -> Optional[str]:
    text = f" {norm_text(message)} "
    hits = [(len(p), z) for z, ps in phrases.items() for p in ps if p and f" {p} " in text]
    return max(hits)[1] if hits else None


# A province is not a comarca: these are the ones the app covers in each
_PROVINCES = {
    "soria": ("soria_pinar_grande", "soria_urbion"), "segovia": ("segovia_montes",), "avila": ("avila_gredos",),
    "madrid": ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "sierra_oeste"),
    "guadalajara": ("cantalojas_galve",), "burgos": ("burgos_pinares",), "rioja": ("rioja_cameros",),
    "teruel": ("teruel_albarracin",),
}


def find_province(message: str, zones_cfg: Dict[str, Any]) -> Tuple[str, Tuple[str, ...]]:
    """(province as people write it, comarcas of the app in it), or ("", ())."""
    words = norm_text(message).split()
    for name, zones in _PROVINCES.items():
        if name in words:
            return {"avila": "Ávila", "rioja": "La Rioja"}.get(name, name.capitalize()), tuple(z for z in zones if z in zones_cfg)
    return "", ()


def _pct(v: float) -> str:
    return "menos del 1 %" if v < 1 else f"{v:.0f} %"


def is_banned(acc: Dict[str, Any]) -> bool:
    return acc["shares"]["prohibido"] + acc["shares"]["otono"] + acc.get("closed_pct", 0.0) >= 97


def headline(acc: Dict[str, Any]) -> str:
    """One sentence that answers «can I gather here?»."""
    if acc.get("closed"):  # the sentence about that day goes first in the answer: closed_note()
        other_days = headline({**acc, "closed": None, "closed_pct": 0.0})
        return f"**Los demás días:** {other_days.replace('**', '')}"
    s = acc["shares"]
    banned = s["prohibido"] + s["otono"]
    if is_banned(acc):
        return ("**En esta fecha, no.** Aquí solo se permite recolectar en otoño (del 22 de septiembre al 21 de diciembre) y con permiso."
                if s["otono"] > s["prohibido"] else "**No: aquí está prohibido recolectar.**")
    main = max(("coto", "sin_confirmar", "sin_coto"), key=s.__getitem__)
    text = {"coto": "Sí, pero necesitas permiso.",
            "sin_confirmar": "No lo des por permitido: pregunta antes de ir.",
            "sin_coto": "No consta ningún coto, pero puede ser finca privada: entonces necesitas permiso del dueño."}[main]
    free = next((g["who"] for g in acc["groups"] if g["kind"] == "sin_coto" and g["who"].startswith("Libre")), "")
    kilos = re.search(r"hasta \d+ kg al día", free)
    if main == "sin_coto" and kilos:
        text = f"Sí, y sin permiso: {kilos.group(0)}. Si ves carteles de coto o de finca, mandan ellos."
    if 15 <= s["coto"] and s[main] < 60:
        rest = f"{kilos.group(0)} salvo cartel" if kilos and s["sin_confirmar"] < 15 else "pregunta antes de ir"
        text = f"Depende del punto: el {_pct(s['coto'])} es coto y necesita permiso; en lo demás, {rest}."
    burnt = acc["burnt_pct"]
    if burnt >= 80:
        return f"**Este año, mejor no: ha ardido el {_pct(burnt)} de este terreno.** En lo que se salvó: {text[0].lower()}{text[1:]}"
    if burnt >= 30:
        return f"**Cuidado: ha ardido el {_pct(burnt)} de este terreno.** En el resto: {text[0].lower()}{text[1:]}"
    if banned >= 3:
        return f"**Cuidado: en el {_pct(banned)} del bosque está prohibido.** En el resto: {text[0].lower()}{text[1:]}"
    return f"**{text}**"


def closed_note(closed: Dict[str, Any], moved: bool = False) -> str:
    """A day of the week when nobody may gather, before anything else. `moved`: the answer is about the next open day."""
    return (f"**El {closed['day_text']} no se puede ir.** {closed['rule']}. "
            f"El primer día que se puede es el **{closed['next_open_text']}**{', y de ese día te hablo:' if moved else '.'}")


def fire_line(acc: Dict[str, Any]) -> str:
    if acc["burnt_pct"] < 1:
        return ""
    return (f"- **Incendio:** ha ardido el {_pct(acc['burnt_pct'])} de este terreno. No entres en la parte quemada: "
            "pueden caer árboles y hay trabajos con maquinaria.")


def access_lines(acc: Dict[str, Any], permit_status: Any) -> List[str]:
    """One line per legal situation. `permit_status(legal_info)` says whether the user already holds that permit."""
    lines: List[str] = []
    rows = [g for g in acc["groups"] if g["pct"] >= 1.0 or g["kind"] == "prohibido" and g["pct"] >= 0.2]
    for g in rows[:5]:
        info, share = g["info"], "" if g["pct"] >= 97 else f" ({_pct(g['pct'])} del bosque)"
        url = f" {info['permit_url']}" if info.get("permit_url") else ""
        note = str(info.get("permit_note") or "").strip()
        if g["kind"] == "coto":
            note = re.sub(r"^Solo en otoño: [^.]*\. ", "", note)
            who = f"Acotado {g['who']}" if re.match(r"[A-Z]+-\d", g["who"]) else f"Coto de {g['who']}"
            lines.append(f"- **{who}{share}:** hace falta su permiso. {note} {permit_status(info)}{url}")
        elif g["kind"] == "sin_confirmar":
            lines.append(f"- **{info['label'].split(' — ')[0]} · {g['who']}{share}:** {note}{url}" if info["label"].startswith("Monte")
                         else f"- **Dueño sin confirmar{share}:** {note}")
        elif g["kind"] == "prohibido":
            label = re.sub(r"^(Prohibido|No recolectar) — ", "", info["label"])
            lines.append(f"- **Prohibido{share}:** {label}.{url}")
        elif g["kind"] == "otono":
            lines.append(f"- **Solo en otoño{share}:** en esta fecha está prohibido.{url}")
        elif g["who"]:
            lines.append(f"- **{g['who'].replace(' — ', ', ')}{share}:** {note}{url}")
        else:
            lines.append(f"- **Sin coto conocido{share}:** respeta los bandos municipales y pide permiso si es finca privada.")
    if fire_line(acc):
        lines.append(fire_line(acc))
    return [re.sub(r" {2,}", " ", line) for line in lines]


def comarca_line(acc: Dict[str, Any]) -> str:
    """The same, for a whole comarca, in one sentence."""
    s = acc["shares"]
    parts = [(s["coto"], "es coto y necesita permiso"), (s["prohibido"] + s["otono"], "está prohibido en esta fecha"),
             (s["sin_confirmar"], "está sin confirmar: pregunta antes"), (s["sin_coto"], "no tiene coto conocido")]
    text = "; ".join(f"el {_pct(p)} {t}" for p, t in parts if p >= 1)
    return f"**Antes de ir, el permiso:** depende del punto exacto. Del bosque de esta comarca, {text}. Dime un lugar y te lo miro."


def describe(place: Dict[str, Any]) -> str:
    town = place.get("m") or place.get("p") or ""
    return f"{place['n']} ({town})" if town and town != place["n"] else str(place["n"])


def scope_note(place: Dict[str, Any], acc: Dict[str, Any]) -> str:
    if place["k"] == "municipio":
        part = place.get("part", 1.0)
        return ("He mirado todo el municipio." if part >= 0.97 else
                f"He mirado la parte del municipio que tengo en el mapa ({_pct(100 * part)}).") + " Dime un paraje y afino más."
    if place["k"] == "paraje":
        return f"He mirado unos {place.get('r', POINT_RADIUS_M):.0f} m alrededor. El límite exacto está en el mapa."
    if place["k"] == "agua":
        return "He mirado los 800 m de orilla. El límite exacto está en el mapa."
    return "He mirado todo el monte. El límite exacto está en el mapa."

"""Deterministic, accent-insensitive species NLP resolver and species-specific legal cues for Recolector+."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple
import unicodedata


def _fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", str(text or "").lower())
    norm = "".join(ch for ch in norm if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", norm).strip()


# Strong explicit patterns ordered from most specific to more general
_NISCALO_RE = re.compile(
    r"\b("
    r"niscalos?|mizcalos?|robellon(?:es)?|rebollon(?:es)?|rovello(?:ns|s)?|"
    r"guiscanos?|lactarius|deliciosus|sanguifluus|vinosus"
    r")\b"
)

_CARDO_STRONG_RE = re.compile(
    r"\b("
    r"(?:setas?|hongos?)\s+de\s+cardos?|"
    r"pleurotus|eryngii|girgola\s+de\s+panical"
    r")\b"
)

_CARDO_BARE_RE = re.compile(r"\bcardos?\b")

# Toponymic prefixes right before «cardo(s)» that indicate a place name («el Cerro del Cardo», «El Cardo»)
_CARDO_PLACE_PREFIX_RE = re.compile(
    r"\b(?:el|del|al|cerro|puerto|pico|alto|valle|arroyo|fuente|prado|sierra|"
    r"collado|pena|loma|cuerda|camino|dehesa|casa|venta|puente|barrio|monte|finca)\s+"
    r"(?:(?:de|del|de\s+los|de\s+las)\s+)?cardos?\b"
)

# Foraging/mushroom context words that disambiguate bare «cardo / cardos» as Pleurotus eryngii
_CARDO_FORAGING_CONTEXT_RE = re.compile(
    r"\b("
    r"setas?|hongos?|recoger|coger|buscar|buscando|recolectar|recoleccion|"
    r"hay|salen|salir|brotan|brotacion|temporada|cesta|especie|comer|"
    r"praderas?|pastizal(?:es)?|erial(?:es)?|permiso|coto|talla|cupo"
    r")\b"
)

_EDULIS_RE = re.compile(r"\b(boletus\s+edulis|edulis|hongos?\s+blancos?|calabaza)\b")
_PINOPHILUS_RE = re.compile(r"\b(boletus\s+pinophilus|pinophilus|pinicola|hongos?\s+rojos?)\b")
_AEREUS_RE = re.compile(r"\b(boletus\s+aereus|aereus|hongos?\s+negros?|suros?|bronceados?)\b")
_RETICULATUS_RE = re.compile(
    r"\b(boletus\s+reticulatus|reticulatus|aestivalis|(?:hongos?|boletus)\s+de\s+verano)\b"
)

# All normalized species tokens to keep out of toponym matching in places.py
SPECIES_STOPWORDS: Tuple[str, ...] = (
    "niscalo",
    "niscalos",
    "mizcalo",
    "mizcalos",
    "robellon",
    "robellones",
    "rebollon",
    "rebollones",
    "rovello",
    "rovellons",
    "guiscano",
    "guiscanos",
    "lactarius",
    "deliciosus",
    "sanguifluus",
    "vinosus",
    "cardo",
    "cardos",
    "pleurotus",
    "eryngii",
    "girgola",
    "panical",
    "edulis",
    "pinophilus",
    "pinicola",
    "aereus",
    "suro",
    "suros",
    "bronceado",
    "reticulatus",
    "aestivalis",
    "calabaza",
)

# Field intent keywords (with & without Spanish accents) so species queries never route as greetings
SPECIES_FIELD_KEYWORDS: Tuple[str, ...] = (
    "niscalo",
    "níscalo",
    "mizcalo",
    "mízcalo",
    "robellon",
    "robellón",
    "rebollon",
    "rebollón",
    "rovello",
    "rovelló",
    "guiscano",
    "guíscano",
    "lactarius",
    "deliciosus",
    "sanguifluus",
    "cardo",
    "pleurotus",
    "eryngii",
    "girgola",
    "gírgola",
    "pinicola",
    "pinícola",
    "suro",
    "aestivalis",
    "calabaza",
)


def resolve_species_from_text(text: str) -> Optional[str]:
    """Return canonical species ID mentioned in free-form Spanish text, or None if not mentioned."""
    folded = _fold(text)
    if not folded:
        return None

    if _NISCALO_RE.search(folded):
        return "niscalo"

    if _CARDO_STRONG_RE.search(folded):
        return "cardo"

    if _CARDO_BARE_RE.search(folded):
        # Reject place-name usages like «Voy al Cerro del Cardo» or «¿Qué tal El Cardo?»
        # unless the user also mentions explicit mushroom/foraging context.
        has_place_prefix = bool(_CARDO_PLACE_PREFIX_RE.search(folded))
        has_foraging_ctx = bool(_CARDO_FORAGING_CONTEXT_RE.search(folded))
        if has_foraging_ctx and not (has_place_prefix and "seta" not in folded and "setas" not in folded):
            return "cardo"

    if _PINOPHILUS_RE.search(folded):
        return "pinophilus"
    if _AEREUS_RE.search(folded):
        return "aereus"
    if _RETICULATUS_RE.search(folded):
        return "reticulatus"
    if _EDULIS_RE.search(folded):
        return "edulis"

    return None


def species_legal_cue(
    species: Optional[str],
    *,
    legal_zone_id: Optional[int] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> str:
    """Return a concise species-specific legal/sustainability cue for field replies."""
    if legal_zone_id == 0:
        return ""
    sp = str(species or "").strip().lower()
    if sp == "niscalo":
        custom_note = str((profile or {}).get("legal_note") or "").strip()
        if custom_note:
            return custom_note
        return (
            "Normativa níscalo: talla mínima orientativa de 4 cm de sombrero; "
            "prohibido usar rastrillos, azadas o remover la pinocha/hojarasca."
        )
    if sp == "cardo":
        if legal_zone_id == 2 or legal_zone_id is None:
            return (
                "Normativa seta de cardo: talla mínima orientativa de 3 cm; "
                "en pastizales, eriales o fincas privadas/cercadas sin coto necesitas permiso expreso del propietario o titular."
            )
        if legal_zone_id == 1:
            return (
                "Normativa seta de cardo: talla mínima orientativa de 3 cm; "
                "comprueba que el permiso del coto incluye pastizales y no entres en fincas privadas o cercadas sin autorización."
            )
    return str((profile or {}).get("legal_note") or "").strip()

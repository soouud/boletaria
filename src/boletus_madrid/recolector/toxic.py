"""Questions about eating mushrooms: which ones the chat must say never to eat, and which only get the usual warning."""

from __future__ import annotations

import re
from typing import List, Tuple

from .places import norm_text
from .species_nlp import resolve_species_from_text

TOXICOLOGY_ES = "Servicio de Información Toxicológica: **91 562 04 20** (24 horas)"

# (how it is called in the answer, how people write it). Patterns see the text as `norm_text` leaves it: no accents, no capitals
_DEADLY = (
    ("Amanita phalloides (oronja verde)", r"(?:amanitas? )?(?:ph?|f)al+o[iy]d\w*|oronjas? [vb]erdes?|[cs]icutas? [vb]erdes?|hongos? de la muerte"),
    ("Amanita verna (cicuta blanca)", r"amanitas? [vb]ernas?|[cs]icutas? blancas?"),
    ("Amanita virosa (cicuta fétida)", r"(?:amanitas? )?[vb]irosas?|[cs]icutas? fetidas?|angel(?:es)? destructor(?:es)?"),
    ("Galerina marginata", r"galerinas? mar[gj]inatas?"),
    ("Lepiota brunneoincarnata", r"(?:lepiotas? )?brun+e?o ?incarnat\w+"),
    ("Cortinarius orellanus (cortinario de montaña)", r"cortinar\w+ (?:orel+an\w+|rubel+us|de (?:la )?montana)"),
    ("Gyromitra esculenta (bonete o falsa colmenilla)", r"[gj][iy]rom[iy]tr\w+(?: esculent\w+)?|bonetes?|falsas? (?:colmenillas?|morchel+as?)"),
    ("Paxillus involutus (paxilo enrollado)", r"pax+il+(?:us|os?)(?: in[vb]olut\w+| enrol+ad\w+)?"),
    ("Tricholoma equestre (seta de los caballeros)", r"tric?h?olomas? equestr\w+|(?:setas?|hongos?) de (?:los )?caballeros?"),
)
_TOXIC = (
    ("Amanita muscaria (matamoscas)", r"(?:amanitas? )?mus?carias?|mata ?moscas?|falsas? oronjas?"),
    ("Amanita pantherina (amanita pantera)", r"(?:amanitas? )?pant?h?erinas?|amanitas? panteras?"),
    ("Entoloma sinuatum (seta engañosa)", r"ent[oe]lomas?(?: \w*(?:sinuat|livid)\w+)?|setas? (?:enganosas?|perfidas?)"),
    ("Omphalotus olearius (seta de olivo)", r"h?om[pf]h?al+ot\w+(?: \w*(?:olear|il+ud)\w+)?|(?:setas?|hongos?) (?:de|del) (?:los )?olivos?"),
    ("Rubroboletus satanas (boleto de Satanás)", r"(?:rubroboletus|bolet\w+)(?: de)? satan\w*|satan(?:as|ico)"),
    ("Clitocybe rivulosa", r"clitoc[iy]bes? (?:rivulos|dealbat)\w+"),
    ("Hypholoma fasciculare", r"h[iy](?:ph|f)olomas?(?: fascicular\w*)?"),
    ("Tricholoma pardinum", r"tric?h?olomas? (?:pardin|tigrin)\w+"),
    ("Lactarius torminosus (falso níscalo)", r"(?:lactarius )?torminos\w+|falsos? (?:niscalos?|mizcalos?|robel+on\w*)"),
    ("Russula emetica", r"rus+ulas? emeticas?"),
    ("Agaricus xanthodermus (champiñón amarillento)", r"(?:agaricus )?xanthoderm\w+|champinon(?:es)? amaril+\w+"),
)
_DEADLY_KINDS = (("las Amanitas", r"amanitas?|[cs]icutas?"), ("las Galerinas", r"galerinas?"), ("las Lepiotas", r"lepiotas?"),
                 ("los Cortinarius", r"cortinari\w+"))
_TOXIC_KINDS = (("las Inocybe", r"inoc[iy]bes?"), ("las Clitocybe", r"clitoc[iy]bes?"))
# Named like the ones above, but eaten: they get the usual warning, not «it kills»
_OTHERS = r"amanitas? (?:c(?:ae|e)sare\w*|de (?:los )?cesar\w*|rubescens)|lepiotas? procera"

_GOOD_ONES = re.compile(r"\bbolet(?:us|os?)\b")
_ASKS_TO_EAT = re.compile(
    # «¿Dónde se come bien?» and «¿dónde puedo comer?» are about restaurants
    r"(?<!\bdonde )\bse com(?:en?|eria\w*)\b(?! (?:bien|mal|mejor|barato|rico)\b(?! (?:hech|coc|frit|pasad|asad)))"
    r"|(?<!\bdonde )(?<!\bdonde se )\b(?:puedo|podemos|pueden?|podr\w+) (?:\w+ )?comer(?:se)?\b"
    r"|\bcomer(?:me|nos|te|se)?l[ao]s?\b|\bl[ao]s? com(?:o|emos)\b|\bsegur[oa]s? (?:\w+ )?comer\b"
    r"|\bl[ao]s? (?:puedo|podemos) (?:probar|tomar|consumir)\b|\bse (?:consumen?|pueden? (?:probar|consumir))\b|\bsentar\w* mal\b"
    r"|\b(?:es|son|valen?|sirven?|buen[oa]s?|apt[oa]s?|segur[oa]s?) para (?:comer|(?:el )?consumo(?! propio))\b"
    r"|\b(?:est?[ao]s?) setas? (?:es|son|sera\w*) buen\w+|\b(?:es|son|sera\w*|estan?) buen[oa]s? est?[ao]s? (?:setas?|hongos?)\b"
    r"|\b(?:comestibles?|toxic[oa]s?|toxinas?|venen(?:o|os|os[oa]s?)|mortal(?:es)?)\b")
_COOKS = re.compile(
    r"\b(?:cocin(?:o|amos|ar|ad[oa]s?)|freir|guis(?:o|ar)|saltear?|herv\w*|hierv\w*|cocer|cue[cz]\w*|escald\w*|recetas?|(?:a|en) la (?:sarten|plancha|cazuela)|"
    r"prepar\w+ (?:(?:el|l[ao]s?|un[ao]s?|est?[ao]s?) )?(?:setas?|boletus|niscalos?|cardos?|hongos?|edulis))\b")
_COOKS_IT = re.compile(
    r"\b(?:(?:cocinar|freir|guisar|saltear|hervir|cocer)l[ao]s?|se (?:cocinan?|hierven?|cuecen?)|"
    r"l[ao]s? (?:cocino|frio|guiso|salteo|hiervo|cuezo|\w+ (?:a|en) la (?:sarten|plancha|cazuela)))\b")
_DINING = re.compile(r"\b(?:restaurantes?|bar(?:es)?|asador(?:es)?|merenderos?|menu|bocadillos?|sitios? (?:\w+ )?para comer)\b")
_MUSHROOM = re.compile(r"\b(?:setas?|hongos?|boletus|niscalos?)\b")
_PHOTO = re.compile(r"\b(?:fotos?|imagen(?:es)?|vision)\b")
_TRUSTS = re.compile(r"\bfi(?:o|ar\w*|amos)\b")
_ATE = re.compile(
    r"\b(?:comi|comio|comimos|comieron|comido|comiendo|cene|ceno|cenamos|cenado|probe|probado|tomado|tragado|"
    r"(?:tras|despues de|acab\w+ de) (?:haber(?:me|se|nos)? )?(?:comer|cenar|probar|tomar|tragar)\w*)\b")
_TOOK_A_PHOTO = re.compile(r"\b(?:tom|hech|hic|sac)\w* (?:\w+ ){0,2}(?:fotos?|imagen(?:es)?)\b")


def _named(text: str) -> List[Tuple[str, str, bool]]:
    """(name, group, deadly) of every poisonous mushroom mentioned. A species is not counted again as its genus."""
    text = re.sub(rf"\b(?:{_OTHERS})\b", " ", text)
    found = []
    for group, rows, deadly in (("species", _DEADLY, True), ("species", _TOXIC, False), ("kind", _DEADLY_KINDS, True), ("kind", _TOXIC_KINDS, False)):
        for name, pattern in rows:
            text, hits = re.subn(rf"\b(?:{pattern})\b", " ", text)
            if hits:
                found.append((name, group, deadly))
    return found


def answer(message: str) -> str:
    """Fixed answer when the message names a poisonous mushroom, or an empty text."""
    found = _named(norm_text(message))
    if not found:
        return ""
    lines = []
    for name, group, deadly in found[:3]:
        if group == "species":
            lines.append(f"**No. {name} no se come: {'puede matar' if deadly else 'es tóxica y puede intoxicar gravemente'}.**")
        else:
            lines.append(f"**No la comas. Entre {name} hay setas que {'matan' if deadly else 'intoxican gravemente'}.**")
    return "\n".join(lines) + (
        "\n\nCocinarla no la hace segura. Y yo no puedo decirte qué seta es por una foto o una descripción: enséñasela a un micólogo.\n\n"
        f"Si alguien la ha comido, **llama ya al 112** o al {TOXICOLOGY_ES}. Hazlo aunque se encuentre bien.")


def ate_it(message: str) -> bool:
    """Somebody has already eaten a mushroom known to be poisonous."""
    text = norm_text(message)
    return bool(_ATE.search(_TOOK_A_PHOTO.sub(" ", text))) and bool(_named(text))


def about_eating(message: str) -> str:
    """'edibility': may it be eaten? 'cooking': how to cook a mushroom the app knows. Empty: something else."""
    text = norm_text(message)
    if _DINING.search(text) and not _MUSHROOM.search(text):
        return ""
    if _ASKS_TO_EAT.search(text) or _PHOTO.search(text) and _TRUSTS.search(text):
        return "edibility"
    if _COOKS.search(text) or _COOKS_IT.search(text):
        if (_GOOD_ONES.search(text) or resolve_species_from_text(message)) and not _PHOTO.search(text):
            return "cooking"
        if _COOKS_IT.search(text) or _MUSHROOM.search(text) or _PHOTO.search(text):
            return "edibility"
    return ""

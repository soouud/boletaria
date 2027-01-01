"""Context Builder: extracts real, grounded geospatial, microclimate & legal data from BoletusEngine."""

from datetime import date
from functools import lru_cache
import math
import re
from typing import Any, Dict, List, Optional, Tuple
import unicodedata

import yaml

from ..account.store import VALID_SPECIES, VALID_ZONES
from ..config import CONFIG_DIR, load_zones_config
from ..geo.legal_official import load_legal_refs
from ..model.engine import BoletusEngine, MultiZoneEngine
from ..model.suitability import is_off_season
from ..permit_links import permit_link
from . import dates, plain
from .species_nlp import species_legal_cue


def _norm_text(s: str) -> str:
    txt = unicodedata.normalize("NFKD", str(s or "").lower())
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _is_permit_valid_on_date(permit: Dict[str, Any], target_date_iso: str) -> Tuple[bool, str]:
    """Return (is_valid, reason_es) checking permit valid_from / valid_to against target_date."""
    try:
        target_dt = date.fromisoformat(str(target_date_iso)[:10])
    except ValueError:
        return True, "fecha no verificable"

    vf_raw = str(permit.get("valid_from") or "").strip()[:10]
    vt_raw = str(permit.get("valid_to") or "").strip()[:10]
    try:
        if vf_raw:
            vf = date.fromisoformat(vf_raw)
            if target_dt < vf:
                return False, f"entra en vigor el {vf_raw}"
    except ValueError:
        pass
    try:
        if vt_raw:
            vt = date.fromisoformat(vt_raw)
            if target_dt > vt:
                return False, f"caducó el {vt_raw}"
    except ValueError:
        pass
    return True, f"vigente hasta {vt_raw}" if vt_raw else "vigente"


# Named places where the answer must be "no" (or "confirm first") whatever the weather says.
# Same sources as config/legal_refs.json; review the temporary closures every season.
PLACE_ALERTS: Tuple[Dict[str, Any], ...] = (
    {
        "aliases": ("iruelas",),
        "text": "**No vayas a recolectar al Valle de Iruelas.** El monte está cerrado a la recolección, también con "
                "permiso, tras el incendio de julio de 2026: hay trabajos con maquinaria y árboles quemados que pueden caer.",
        "url": "https://www.micocyl.es/noticias/prohibida-la-recoleccion-de-setas-en-el-monte-no-60-valle-de-iruelas-del-acotado-gredos",
    },
    {
        "aliases": ("hayedo de montejo",),
        "aliases_in_zone": {"sierra_rincon": ("hayedo",)},
        "text": "**En el Hayedo de Montejo está prohibido recolectar setas**, todo el año y sin excepciones. "
                "Solo se puede entrar en visita guiada.",
        "url": "https://www.sierradelrincon.org",
    },
    {
        "aliases": ("laguna negra", "circos glaciares", "picos de urbion", "pico urbion"),
        "text": "**No recolectes en la Zona de Reserva de la Laguna Negra y Urbión sin confirmarlo antes.** Es la zona "
                "de mayor protección y su plan no aclara si se pueden coger setas. Pregunta en el Parque Natural.",
        "url": "https://patrimonionatural.org/espacios-naturales/parque-natural/parque-natural-laguna-negra-y-circos-glaciares-de-urbion",
    },
    {
        "aliases": ("penalara", "cuerda larga", "cabezas de hierro", "bola del mundo", "siete picos"),
        "text": "**En las cumbres del Parque Nacional (Peñalara, Cuerda Larga y las demás zonas de Reserva y Uso "
                "Restringido A) está prohibido recolectar.** En el resto del Parque solo se puede en los cotos "
                "autorizados, con su permiso. Mira el punto exacto en el mapa antes de ir.",
        "url": "https://www.parquenacionalsierraguadarrama.es/normativa/actividades-prug/329-recogida-setas",
    },
    {
        "aliases": ("incendio", "quemad", "fuego"),
        "general": True,  # only when the question names no place: then the map gives a better answer
        "zones": ("avila_gredos", "sierra_oeste"),
        "text": "**Los incendios de julio de 2026 quemaron más de la mitad de la comarca de Gredos – El Tiemblo y un tercio "
                "de la Sierra Oeste.** No entres en los montes quemados: hay riesgo de caída de árboles y, donde trabaja "
                "maquinaria, no se permite recolectar en Castilla y León. En el mapa esas zonas ya aparecen sin potencial.",
        "url": "https://www.micocyl.es/noticias/el-monte-quemado-no-es-sitio-para-la-cesta-precauciones-en-la-zona-afectada-por-el-incendio",
    },
    {
        "aliases": ("incendio", "quemad", "fuego", "la mierla"),
        "general": True,
        "zones": ("cantalojas_galve",),
        "text": "**El incendio de La Mierla (julio de 2026) quemó el 16 % del bosque de esta comarca,** sobre todo en Bustares, "
                "Albendiego y Condemios de Arriba. Cantalojas, Galve y Campisábalos se libraron. No entres en lo quemado: "
                "pueden caer árboles. En el mapa ya aparece sin potencial.",
        "url": "https://docm.jccm.es/docm/descargarArchivo.do?ruta=2026/09/03/pdf/2026_6425.pdf&tipo=rutaDocm",
    },
    {
        "aliases": ("tejera negra",),
        "text": "**En el Hayedo de Tejera Negra está prohibido recolectar setas:** lo dice la ley del Parque Natural de la Sierra Norte "
                "de Guadalajara. Queda al oeste de lo que cubre el mapa.",
        "url": "https://boe.es/buscar/doc.php?id=BOE-A-2011-7753",
    },
)


_UNBURNED_QUERY = re.compile(
    r"\b(?:no\s+(?:est[aeo]\w*\s+)?(?:se\s+ha\w*\s+)?|sin\s+|fuera\s+de\w*\s+(?:la\s+zona\s+|lo\s+|los\s+montes\s+)?)"
    r"(?:zonas?\s+|montes?\s+|sitios?\s+)?(?:quemad|incendio|fuego)"
)


def find_place_alert(message: str, zone_id: str, general: bool = True) -> Optional[Dict[str, Any]]:
    """Closed or prohibited place named in the question, if any. `general=False` skips comarca-wide warnings."""
    text = _norm_text(message)
    for alert in PLACE_ALERTS:
        if alert.get("general"):
            if not general or _UNBURNED_QUERY.search(text):
                continue
        aliases = (*alert["aliases"], *alert.get("aliases_in_zone", {}).get(zone_id, ()))
        if zone_id in alert.get("zones", (zone_id,)) and any(a in text for a in aliases):
            return alert
    return None


def _permit_covers_official_coto(permit: Dict[str, Any], tokens: List[str]) -> bool:
    """A permit is only valid in the coto that issued it: match its own name, never the comarca's."""
    text = _norm_text(f"{permit.get('coto_name', '')} {permit.get('municipality', '')}").replace("valle del lozoya", "")
    return any(t in text for t in tokens)


def _permit_matches_coto(
    permit: Dict[str, Any],
    municipality: str,
    zone_id: str,
    zone_name: str,
) -> bool:
    """Match a user's saved permit against a specific coto municipality/zone."""
    haystack = _norm_text(
        f"{permit.get('coto_name', '')} {permit.get('municipality', '')} {permit.get('notes', '')}"
    )
    if not haystack:
        return False

    muni_norm = _norm_text(municipality)
    # Exact key tokens per regulated coto / municipality
    key_groups: List[Tuple[str, Tuple[str, ...]]] = [
        ("rascafria", ("rascafria", "valle del lozoya", "coto micologico de rascafria")),
        ("lozoya", ("lozoya", "valle del lozoya")),
        ("miraflores", ("miraflores",)),
        ("canencia", ("canencia",)),
        ("cercedilla", ("cercedilla", "guadarrama", "pedriza", "san blas", "fuenfria", "micocyl")),
        ("guadarrama", ("guadarrama", "cercedilla", "pedriza", "san blas", "navacerrada", "micocyl")),
        ("rincon", ("sierra del rincon", "montejo", "puebla de la sierra", "hiruela")),
        ("rozas", ("rozas de puerto real", "castanar", "sierra oeste", "cenicientos", "cadalso")),
    ]
    for marker, aliases in key_groups:
        if marker in muni_norm:
            if any(alias in haystack for alias in aliases):
                return True
            return False

    # Fallback: match significant words (>3 chars) from municipality or zone_name
    stop = {"sierra", "madrid", "valle", "coto", "entorno", "comunidad", "reserva", "zona"}
    tokens = [t for t in muni_norm.split() if len(t) > 3 and t not in stop]
    if tokens and any(t in haystack for t in tokens):
        return True
    zone_tokens = [t for t in _norm_text(zone_name).split() if len(t) > 4 and t not in stop]
    if zone_tokens and any(t in haystack for t in zone_tokens):
        return True
    return False


def quota_of(permit: Dict[str, Any]) -> Optional[float]:
    """Kilos a day of a saved permit; None if nobody wrote them down. A made-up figure could cost a fine."""
    return float(permit.get("daily_quota_kg") or 0) or None


def quota_words(quota: Optional[float]) -> str:
    return f", cupo {quota:.0f} kg/día" if quota else ""


def evaluate_permit_access(
    legal_info: Optional[Dict[str, Any]],
    *,
    zone_id: str,
    zone_name: str,
    target_date_iso: str,
    user_permits: List[Dict[str, Any]],
    species: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate whether the user's saved permits authorize access to a specific terrain point."""
    leg = legal_info or {}
    legal_id = int(leg.get("zone_id", 2))
    municipality = str(leg.get("municipality") or "").strip()
    permit_url = str(leg.get("permit_url") or "").strip()
    permit_note = str(leg.get("permit_note") or "").strip()

    if legal_id == 0:
        area = municipality or str(leg.get("label") or "Zona de Reserva")
        return {
            "status": "prohibited",
            "can_access": False,
            "requires_permit": False,
            "municipality": area,
            "permit_url": permit_url,
            "label_es": "Ese día no se puede" if leg.get("closed_day") else "Recolección prohibida",
            "detail_es": (
                f"{leg['label']}. {permit_note}"
                if leg.get("autumn_only") or leg.get("closed_day")
                else f"Zona estrictamente prohibida ({area}): no se permite recolectar ni siquiera con permiso municipal."
            ),
            "matching_permit": None,
        }

    sp_cue = species_legal_cue(species, legal_zone_id=legal_id)

    if legal_id != 1:
        detail = (
            "No consta ningún coto de setas aquí. Si es una finca privada necesitas permiso del dueño; "
            "respeta la normativa forestal y los bandos municipales."
        )
        if str(leg.get("label")).startswith("Libre"):  # a regional rule with its own limit of kilos
            detail = f"Aquí no consta ningún coto. {permit_note}"
        if sp_cue:
            detail = f"{detail} {sp_cue}"
        return {
            "status": "free_access",
            "can_access": True,
            "requires_permit": False,
            "municipality": municipality,
            "permit_url": permit_url,
            "label_es": "Sin coto conocido",
            "detail_es": detail,
            "matching_permit": None,
        }

    if leg.get("permit_tokens") == []:
        return {
            "status": "unverified",
            "can_access": False,
            "requires_permit": True,
            "municipality": municipality,
            "permit_url": permit_url,
            "label_es": "Sin coto confirmado: consulta antes de ir",
            "detail_es": f"{leg.get('label', '')}. {permit_note}",
            "matching_permit": None,
        }

    # Regulated coto (legal_id == 1): cross-check user's saved permits
    matched_active: Optional[Dict[str, Any]] = None
    only_demo = False
    matched_expired: Optional[Tuple[Dict[str, Any], str]] = None
    for p in user_permits or []:
        if not isinstance(p, dict):
            continue
        if "permit_tokens" in leg:
            if not _permit_covers_official_coto(p, leg["permit_tokens"]):
                continue
        elif not _permit_matches_coto(p, municipality, zone_id, zone_name):
            continue
        if p.get("is_demo"):
            only_demo = True  # sample permits come with every new account: they authorize nothing
            continue
        ok_date, reason = _is_permit_valid_on_date(p, target_date_iso)
        if ok_date:
            matched_active = p
            break
        if matched_expired is None:
            matched_expired = (p, reason)

    coto_label = municipality or f"coto regulado de {zone_name}"
    if matched_active is not None:
        code = str(matched_active.get("code") or "sin código")
        vt = str(matched_active.get("valid_to") or "")
        quota = quota_of(matched_active)
        vt_txt = f", válido hasta {vt}" if vt else ""
        return {
            "status": "authorized",
            "can_access": True,
            "requires_permit": True,
            "municipality": coto_label,
            "permit_url": permit_url,
            "label_es": "Permiso vigente en tu cartera",
            "detail_es": (
                f"Tienes permiso vigente para {coto_label}: «{matched_active.get('coto_name', coto_label)}» "
                f"(código {code}{vt_txt}{quota_words(quota)})."
            ),
            "matching_permit": {
                "coto_name": str(matched_active.get("coto_name") or ""),
                "municipality": str(matched_active.get("municipality") or ""),
                "code": code,
                "valid_from": str(matched_active.get("valid_from") or ""),
                "valid_to": vt,
                "daily_quota_kg": quota,
            },
        }

    if matched_expired is not None:
        exp_p, reason = matched_expired
        code = str(exp_p.get("code") or "sin código")
        url_txt = f" Puedes tramitarlo en {permit_url}." if permit_url else ""
        return {
            "status": "permit_expired",
            "can_access": False,
            "requires_permit": True,
            "municipality": coto_label,
            "permit_url": permit_url,
            "label_es": "Permiso fuera de vigencia",
            "detail_es": (
                f"Tu permiso de «{exp_p.get('coto_name', coto_label)}» ({code}) no cubre el {plain.day(target_date_iso)} "
                f"({reason}). Necesitas un permiso vigente para acceder a {coto_label}.{url_txt}"
            ),
            "matching_permit": {
                "coto_name": str(exp_p.get("coto_name") or ""),
                "code": code,
                "valid_from": str(exp_p.get("valid_from") or ""),
                "valid_to": str(exp_p.get("valid_to") or ""),
                "reason": reason,
            },
        }

    note_txt = f" {permit_note}" if permit_note else ""
    if only_demo:
        note_txt = f" El que aparece en tu cartera es de demostración y no vale en el monte.{note_txt}"
    url_txt = f" Web oficial: {permit_url}" if permit_url else ""
    return {
        "status": "permit_required_missing",
        "can_access": False,
        "requires_permit": True,
        "municipality": coto_label,
        "permit_url": permit_url,
        "label_es": "Requiere permiso de coto (no consta en tu cartera)",
        "detail_es": (
            f"Este punto es del coto de {coto_label} y necesitas su permiso. No tienes ninguno guardado que valga "
            f"para el {plain.day(target_date_iso)}.{note_txt}{url_txt}"
        ),
        "matching_permit": None,
        "only_demo": only_demo,
    }


WEEKDAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTH_NAMES_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


# Verified practical permit guide for the 4 active Madrid comarcas (sourced from
# docs/knowledge/cotos/ACTIVE_ZONES_LICENSES.md & data/cotos_registry/es_madrid.json).
PERMIT_GUIDE_BY_ZONE: Dict[str, Dict[str, Any]] = {
    "guadarrama_lozoya": {
        "zone_name": "Valle del Lozoya y Canencia",
        "summary": (
            "Comarca con cotos municipales regulados independientes (NO interoperables entre municipios) "
            "y el límite del Parque Nacional en las cumbres occidentales."
        ),
        "cotos": [
            {
                "id": "rascafria",
                "name": "Coto Micológico de Rascafría (MUP nº 115, 116 y 117)",
                "aliases": ("rascafria", "puerto de cotos", "el paular", "valle del lozoya"),
                "channel": "Online inmediato (código QR / PDF) o presencial en Ayuntamiento / Oficina de Turismo (Pl. de la Villa, 1).",
                "fees": "5 € (1 día) · 10 € (2 días) · residentes locales con tarifa reducida/gratuita.",
                "quota": "Máx. 10 kg/día por persona (uso recreativo).",
                "portal": "https://tienda.rascafria.org/tienda/setas/permiso-recolector-foraneo/",
                "steps": (
                    "1) Abre el enlace: es el permiso de quien viene de fuera, y el de los vecinos sale más abajo. O acude al Ayuntamiento o a Turismo; "
                    "2) Elige fecha(s) y abona la tasa con tarjeta (5 €/1 día, 10 €/2 días); "
                    "3) Descarga el justificante con QR y llévalo junto a tu DNI."
                ),
                "caveat": "El pase de Rascafría NO sirve en Lozoya, Canencia, Miraflores ni dentro del Parque Nacional.",
            },
            {
                "id": "miraflores",
                "name": "Coto de Miraflores de la Sierra (Pinar de la Morcuera)",
                "aliases": ("miraflores", "morcuera", "pinar de la morcuera"),
                "channel": "Online con tarjeta bancaria o presencial en Oficina de Turismo (Pl. de España).",
                "fees": "5 €/día (pase recreativo foráneo).",
                "quota": "5 a 10 kg/día según bando vigente de campaña.",
                "portal": "https://www.mirafloresdelasierra.es/producto/autorizacion-para-recoleccion-de-setas/",
                "steps": (
                    "1) Accede a mirafloresdelasierra.es (Trámites / Permiso Micológico) o pasa por Turismo; "
                    "2) Selecciona el día de salida y realiza el pago online; "
                    "3) Guarda el comprobante nominal junto al DNI."
                ),
                "caveat": "Válido solo en los montes municipales de Miraflores; no cubre Rascafría ni Canencia.",
            },
            {
                "id": "lozoya",
                "name": "Coto Micológico de Lozoya (Montes de Lozoya)",
                "aliases": ("lozoya", "bar los amigos", "puerto de navafria"),
                "channel": "SOLO PRESENCIAL (sin venta online): Ayuntamiento de Lozoya o punto colaborador Bar Los Amigos.",
                "fees": "5 €/día.",
                "quota": "Máx. 10 kg/día.",
                "portal": "https://www.lozoya.es/coto-micologico/",
                "steps": (
                    "1) Consulta horarios y apertura de campaña en lozoya.es/coto-micologico/; "
                    "2) Saca el pase presencialmente antes de subir al monte en el Ayuntamiento (L-V) o en Bar Los Amigos (fines de semana); "
                    "3) Lleva el ticket físico junto con tu DNI."
                ),
                "caveat": "No existe pasarela online: si subes muy temprano en fin de semana, revisa la hora de apertura del bar colaborador.",
            },
            {
                "id": "canencia",
                "name": "Coto Micológico de Canencia (Puerto de Canencia)",
                "aliases": ("canencia", "puerto de canencia", "abedular"),
                "channel": "Sede Electrónica (requiere Cl@ve / Certificado digital + justificante de transferencia previa) o presencial en Ayuntamiento.",
                "fees": "5 €/día (límite habitual de 2 días por temporada para no empadronados).",
                "quota": "Máx. 10 kg/día.",
                "portal": "https://canencia.sedelectronica.es",
                "steps": (
                    "1) Verifica la apertura de temporada y el número de cuenta municipal en canencia.sedelectronica.es; "
                    "2) Realiza la transferencia previa de 5 €; "
                    "3) Registra la solicitud con Cl@ve/certificado (o en el Ayuntamiento) adjuntando el resguardo bancario."
                ),
                "caveat": "No se puede sacar al instante con tarjeta en el monte: tramítalo con al menos 24–48 h laborables de antelación.",
            },
            {
                "id": "bustarviejo",
                "name": "Coto de Bustarviejo (Ordenanza Fiscal nº 27)",
                "aliases": ("bustarviejo",),
                "channel": "Sede electrónica municipal o Ayuntamiento de Bustarviejo.",
                "fees": "Según Ordenanza nº 27 (consultar tasa vigente de temporada).",
                "quota": "Según bando anual municipal.",
                "portal": "https://www.bustarviejo.org",
                "steps": (
                    "1) Consulta la apertura de campaña en bustarviejo.org; "
                    "2) Solicita el permiso por sede electrónica o en las oficinas municipales antes de salir."
                ),
                "caveat": "Verifica si el monte concreto tiene coto activo esa temporada.",
            },
        ],
        "prohibited": "Parque Nacional de la Sierra de Guadarrama (cumbres occidentales): prohibición estricta (0 kg).",
    },
    "alto_guadarrama": {
        "zone_name": "Alto Guadarrama · Navacerrada y Fuenfría",
        "summary": (
            "Zona de máxima atención legal: confluyen 3 jurisdicciones distintas NO interoperables "
            "(PNSG/PRUG en Madrid, Montes de Valsaín en Segovia y Micocyl El Espinar)."
        ),
        "cotos": [
            {
                "id": "fuenfria_pnsg",
                "name": "Vertiente Madrid (Valle de la Fuenfría, Navacerrada, Siete Picos — PNSG / PRUG)",
                "aliases": ("fuenfria", "cercedilla", "navacerrada", "siete picos", "parque nacional", "pnsg"),
                "channel": "NO existe pase libre individual recreativo en el Parque Nacional (Decreto 18/2020 PRUG).",
                "fees": "No aplica (recolección libre prohibida; solo jornadas micológicas guiadas/autorizadas puntuales).",
                "quota": "0 kg en modalidad libre.",
                "portal": "https://www.parquenacionalsierraguadarrama.es",
                "steps": (
                    "1) En el Parque Nacional NO se puede recolectar con permiso libre; "
                    "2) Para recoger legalmente a menos de 15 min, cruza a la vertiente segoviana: Montes de Valsaín "
                    "o coto Micocyl de El Espinar (SG-50.002/005), o consulta jornadas guiadas en Cercedilla."
                ),
                "caveat": "Sanciones graves por recolectar dentro del perímetro PNSG sin autorización expresa.",
            },
            {
                "id": "valsain",
                "name": "Montes de Valsaín (vertiente Segovia — OAPN)",
                "aliases": ("valsain", "boca del asno", "la granja", "segovia"),
                "channel": "Online inmediato en la Central de Reservas de Parques Nacionales (OAPN).",
                "fees": "Aprox. 5 €/día (foráneos; consultar tarifa de campaña al reservar).",
                "quota": "Máx. 5 kg/día (uso recreativo).",
                "portal": "https://www.reservasparquesnacionales.es/real/parquesnac/usu/html/detalle-actividad-oapn.aspx?cen=27&act=26",
                "steps": (
                    "1) Entra en reservasparquesnacionales.es y selecciona Montes de Valsaín → Aprovechamiento micológico; "
                    "2) Elige fecha, introduce DNI y paga online; "
                    "3) Descarga el permiso nominal en PDF."
                ),
                "caveat": "EXCLUYE la Umbría de Siete Picos (que es Parque Nacional, prohibido) y NO sirve para Micocyl ni Madrid.",
            },
            {
                "id": "micocyl_espinar",
                "name": "Micocyl Segovia — El Espinar / San Rafael (SG-50.002 / SG-50.005)",
                "aliases": ("micocyl", "el espinar", "san rafael", "guadarrama segovia", "puerto de los leones"),
                "channel": "Por internet, a cualquier hora, en permisos.micologiacyl.es. Llega en PDF o por SMS.",
                "fees": "5 € (1 día) · 8 € (2 días) · 40 € (temporada recreativa foráneo).",
                "quota": "Máx. 5 kg/día (recreativo).",
                "portal": "https://permisos.micologiacyl.es/acotado/montes-de-segovia/expedicion_permiso_online",
                "steps": (
                    "1) Abre el enlace: es el formulario de Montes de Segovia; "
                    "2) pon tus datos, tu código postal y el día, y paga con tarjeta; "
                    "3) guarda el PDF en el móvil y en «Cuenta», apartado «Permisos»."
                ),
                "caveat": "Válido solo en montes adheridos a Micocyl Segovia; NO válido en Valsaín ni en la vertiente de Madrid.",
            },
        ],
        "prohibited": "Parque Nacional de la Sierra de Guadarrama y Umbría de Siete Picos: prohibición absoluta.",
    },
    "sierra_rincon": {
        "zone_name": "Sierra del Rincón · Montejo y Puebla",
        "summary": (
            "Reserva de la Biosfera sin coto online unificado en los montes públicos exteriores, "
            "pero con prohibición total e innegociable en el Hayedo de Montejo."
        ),
        "cotos": [
            {
                "id": "hayedo_montejo",
                "name": "Hayedo de Montejo (Sitio Natural de Interés Nacional)",
                "aliases": ("hayedo", "hayedo de montejo", "montejo"),
                "channel": "PROHIBICIÓN ABSOLUTA de recolección micológica (solo visitas guiadas de interpretación ambiental).",
                "fees": "No existe permiso de recolección.",
                "quota": "0 kg.",
                "portal": "https://www.sierradelrincon.org",
                "steps": (
                    "La recogida de setas está completamente prohibida dentro del Hayedo de Montejo y su zona núcleo. "
                    "Para dudas sobre el límite exacto llama al Centro de Recursos de la Sierra del Rincón (91 869 70 58)."
                ),
                "caveat": "Acceso estrictamente controlado y vigilado por guardería forestal.",
            },
            {
                "id": "rincon_exterior",
                "name": "Montes Públicos Exteriores (Puebla de la Sierra, La Hiruela, Horcajuelo, Prádena)",
                "aliases": ("puebla", "puebla de la sierra", "hiruela", "horcajuelo", "pradena", "sierra del rincon"),
                "channel": "Sin coto online unificado (0 € en MUP público no acotado); verificar siempre bandos locales y cartelería.",
                "fees": "0 € en montes de utilidad pública sin acotamiento local activo.",
                "quota": "Tope prudencial 3 kg/día (uso propio, sin comercialización).",
                "portal": "https://www.sierradelrincon.org",
                "steps": (
                    "1) Comprueba antes de salir que tu rodal está FUERA del Hayedo de Montejo y de fincas privadas valladas; "
                    "2) Confirma en el ayuntamiento local o en el Centro de Recursos (91 869 70 58) si hay bando de temporada; "
                    "3) No cruces el límite provincial hacia Guadalajara (El Cardoso / Castilla-La Mancha tiene regulación propia)."
                ),
                "caveat": "Trampa fronteriza: al este el límite con Guadalajara cambia de normativa autonómica.",
            },
        ],
        "prohibited": "Hayedo de Montejo y fincas particulares cerradas: prohibición absoluta.",
    },
    "sierra_oeste": {
        "zone_name": "Sierra Oeste · Castañar de Rozas",
        "summary": (
            "Vertiente madrileña sin coto online unificado (con fuerte presencia de fincas privadas prohibidas) "
            "y frontera directa con Ávila (Castañar de El Tiemblo, acotado municipal con permiso propio)."
        ),
        "cotos": [
            {
                "id": "rozas_madrid",
                "name": "Vertiente Madrid (Rozas de Puerto Real, Cenicientos, Cadalso de los Vidrios)",
                "aliases": ("rozas", "rozas de puerto real", "cenicientos", "cadalso", "sierra oeste"),
                "channel": "Sin coto online unificado en MUP público; consultar siempre en el Ayuntamiento de Rozas (91 864 86 47).",
                "fees": "0 € en monte de utilidad pública no acotado (atención: gran parte del castañar es propiedad privada).",
                "quota": "Tope prudencial 3 kg/día (autoconsumo).",
                "portal": "https://www.rozasdepuertoreal.es",
                "steps": (
                    "1) Llama o consulta el tablón del Ayuntamiento de Rozas de Puerto Real (91 864 86 47) para verificar zonas públicas abiertas; "
                    "2) Respeta estrictamente cercados y carteles de «Finca Privada / Prohibida la recolección de castañas y setas»; "
                    "3) No cruces a la provincia de Ávila sin el permiso del acotado correspondiente."
                ),
                "caveat": "Muchas parcelas del castañar son privadas y requieren permiso expreso del propietario.",
            },
            {
                "id": "el_tiemblo",
                "name": "Castañar de El Tiemblo — Ávila (colindante · acotado municipal AV-50001)",
                "aliases": ("tiemblo", "el tiemblo", "avila", "castanar de el tiemblo"),
                "channel": "Ayuntamiento de El Tiemblo u Oficina de Turismo: el acotado es municipal. No consta que sirva el permiso de Micocyl.",
                "fees": "Sin tarifa verificada; consulta en el Ayuntamiento.",
                "quota": "Sin cupo verificado; consulta en el Ayuntamiento.",
                "portal": "https://www.eltiemblo.es",
                "steps": (
                    "1) Pregunta en el Ayuntamiento de El Tiemblo cómo se obtiene el permiso del acotado AV-50001; "
                    "2) No des por válido un permiso de Micocyl; "
                    "3) Lleva el permiso con tu DNI (y ojo con el control de acceso de vehículos en otoño)."
                ),
                "caveat": "Aunque esté a pocos kilómetros de Rozas, pertenece a Castilla y León y es un acotado con permiso propio.",
            },
        ],
        "prohibited": "Fincas particulares no autorizadas y cruce a Ávila sin el permiso del acotado correspondiente.",
    },
    "soria_pinar_grande": {
        "zone_name": "Pinar Grande – Montes de Soria",
        "summary": (
            "Integrado en el Parque Micológico Montes de Soria (PMSO-50.001, ~170.000 ha), la mayor superficie regulada continua de Castilla y León. "
            "Permiso obligatorio antes de recolectar."
        ),
        "cotos": [
            {
                "id": "montes_de_soria",
                "name": "Parque Micológico Montes de Soria (PMSO-50.001)",
                "aliases": ("pinar grande", "montes de soria", "navaleno", "san leonardo", "cabrejas", "abejar", "amogable", "soria"),
                "channel": "Por internet en permisos.micologiacyl.es, o en ayuntamientos y comercios con el cartel.",
                "fees": "10 € (2 días consecutivos recreativo foráneo) · 3 € (temporada local) · 10 € (temporada vinculado recreativo).",
                "quota": "Máx. 5 kg/persona/día en modalidad recreativa (autoconsumo).",
                "portal": "https://permisos.micologiacyl.es/acotado/montes-de-soria/expedicion_permiso_online",
                "steps": (
                    "1) Abre el enlace: es el formulario de Montes de Soria; "
                    "2) pon tus datos, tu código postal y el primer día, y paga; "
                    "3) descarga el permiso y llévalo junto al DNI."
                ),
                "caveat": "El permiso de Montes de Soria NO sirve en el Coto Pinares de Urbión (gestión independiente).",
            },
        ],
        "prohibited": "Recolección sin permiso vigente, uso de rastrillos, bolsas de plástico o recogida nocturna (Decreto 31/2017 CyL).",
    },
    "soria_urbion": {
        "zone_name": "Pinares de Urbión (Vinuesa – Covaleda)",
        "summary": (
            "Coto micológico propio (>24.000 ha) gestionado por los ayuntamientos de Covaleda, Duruelo, Vinuesa, Molinos de Duero, Salduero y Montenegro de Cameros, "
            "independiente de Montes de Soria."
        ),
        "cotos": [
            {
                "id": "pinares_urbion",
                "name": "Coto Micológico Pinares de Urbión",
                "aliases": ("urbion", "pinares de urbion", "vinuesa", "covaleda", "duruelo", "molinos de duero", "salduero", "laguna negra"),
                "channel": "Online y puntos locales autorizados desde pinaresdeurbion.es.",
                "fees": "Tarifa independiente de Montes de Soria según modalidad (consultar campaña vigente en pinaresdeurbion.es).",
                "quota": "Máx. 5 kg/persona/día en modalidad recreativa.",
                "portal": "https://www.pinaresdeurbion.es/licencias/",
                "steps": (
                    "1) Abre el enlace, apartado «Licencias», y comprueba que tu monte es del coto; "
                    "2) Adquiere el pase correspondiente (diario, de fin de semana o vinculado); "
                    "3) Respeta las zonas de máxima protección del Parque Natural Laguna Negra."
                ),
                "caveat": "No se admite el permiso de Montes de Soria dentro del Coto Pinares de Urbión.",
            },
        ],
        "prohibited": "Circo glaciar de la Laguna Negra, zonas de reserva y cumbres de alta montaña de Urbión.",
    },
    "segovia_montes": {
        "zone_name": "Montes de Segovia y Valsaín",
        "summary": (
            "Doble gestión en la vertiente norte de Guadarrama: Acotado Micocyl Montes de Segovia (SG-50002 / SG-50005) "
            "y Montes de Valsaín (gestión propia OAPN / Parques Nacionales)."
        ),
        "cotos": [
            {
                "id": "micocyl_segovia",
                "name": "Montes de Segovia (Micocyl SG-50002 / SG-50005)",
                "aliases": ("segovia", "montes de segovia", "navafria", "el espinar", "micocyl"),
                "channel": "Por internet en permisos.micologiacyl.es. El mismo permiso vale en SG-50002 y SG-50005.",
                "fees": "5 € (1 día) · 8 € (2 días) · 40 € (temporada foráneo) · 15 € (provincial/vinculado) · 5 € (local).",
                "quota": "Máx. 5 kg/persona/día recreativo (50 kg/día comercial).",
                "portal": "https://permisos.micologiacyl.es/acotado/montes-de-segovia/expedicion_permiso_online",
                "steps": (
                    "1) Abre el enlace: es el formulario de Montes de Segovia; "
                    "2) pon tus datos, tu código postal y el día, y paga; "
                    "3) descarga el permiso y llévalo junto al DNI."
                ),
                "caveat": "El permiso Micocyl NO es válido en Montes de Valsaín ni en Zonas de Reserva del Parque Nacional.",
            },
            {
                "id": "valsain_oapn",
                "name": "Montes de Valsaín (OAPN — Parques Nacionales)",
                "aliases": ("valsain", "la granja", "san ildefonso", "balsaín", "oapn"),
                "channel": "Central de Reservas de Parques Nacionales (reservasparquesnacionales.es) o Centro Montes de Valsaín.",
                "fees": "Pase de 1 o 2 días para visitantes foráneos; temporada para empadronados en Segovia (consultar campaña vigente).",
                "quota": "Autoconsumo según resolución anual OAPN.",
                "portal": "https://www.reservasparquesnacionales.es/real/parquesnac/usu/html/detalle-actividad-oapn.aspx?cen=27&act=26",
                "steps": (
                    "1) Accede a reservasparquesnacionales.es → Montes de Valsaín; "
                    "2) Verifica cupo y zonas excluidas (Umbría de Siete Picos y zonas de reserva); "
                    "3) Lleva siempre el permiso nominativo junto al DNI."
                ),
                "caveat": "Gestión totalmente independiente de Micocyl.",
            },
        ],
        "prohibited": "Zonas de Reserva del Parque Nacional Sierra de Guadarrama y Umbría de Siete Picos.",
    },
    "avila_gredos": {
        "zone_name": "Sierra de Gredos – El Tiemblo (Ávila)",
        "summary": (
            "Varios acotados distintos bajo el Decreto 31/2017 CyL: Gredos (Micocyl, AV-50003), El Tiemblo (AV-50001, municipal) y Casillas (AV-50004). "
            "El monte Valle de Iruelas está cerrado a la recolección tras el incendio de julio de 2026. "
            "Mosaico de castañares, rebollares y pinares con alta diversidad de las 4 especies de Boletus."
        ),
        "cotos": [
            {
                "id": "micocyl_avila_gredos",
                "name": "Acotado Micocyl Gredos (AV-50003)",
                "aliases": ("avila", "ávila", "gredos", "navaluenga", "burgohondo", "hoyocasero", "alberche"),
                "channel": "Por internet en permisos.micologiacyl.es, o en los puntos de venta de la zona.",
                "fees": "5 € (1 día recreativo foráneo) · 30 € (temporada recreativa foráneo); tarifas reducidas para locales/vinculados.",
                "quota": "Máx. 5 kg/persona/día en modalidad recreativa (autoconsumo).",
                "portal": "https://permisos.micologiacyl.es/acotado/gredos/expedicion_permiso_online",
                "steps": (
                    "1) Abre el enlace: es el formulario de Gredos (AV-50003); "
                    "2) pon tus datos, tu código postal y el día, y paga; "
                    "3) descarga el permiso y llévalo junto al DNI. No sirve en El Tiemblo ni en Casillas."
                ),
                "caveat": "Prohibida la recolección nocturna, rastrillos y bolsas de plástico (Decreto 31/2017 CyL).",
            },
        ],
        "prohibited": "Monte 60 Valle de Iruelas (cerrado tras el incendio de 2026), Zona de Reserva del Valle de Iruelas, montes quemados y fincas privadas.",
    },
}

# A comarca without its own guide gives none: never another comarca's permits
_NO_GUIDE: Dict[str, Any] = {"zone_name": "", "summary": "", "prohibited": "", "cotos": []}


@lru_cache(maxsize=1)
def _guides() -> Dict[str, Dict[str, Any]]:
    """Every comarca's guide. The newer ones come from the same file as their legal map (config/permit_rules.yaml)."""
    out = dict(PERMIT_GUIDE_BY_ZONE)
    rules = yaml.safe_load((CONFIG_DIR / "permit_rules.yaml").read_text(encoding="utf-8"))
    for zid, zone in load_zones_config().items():
        if zid not in rules:
            continue
        cotos = []
        for p in rules[zid]["permits"]:
            phone = f" Teléfono: {p['phone']}{' (' + p['phone_of'] + ')' if p.get('phone_of') else ''}." if p.get("phone") else ""
            online = bool(p.get("online"))
            cotos.append({
                "id": f"{zid}_{p['ref']}",
                "name": f"{p['owner']}{' — ' + p['where'] if p.get('where') else ''}",
                "aliases": tuple(dict.fromkeys([_norm_text(p["owner"]), *p.get("aliases", ())])),
                "channel": p["buy"] + phone,
                "fees": p["price"],
                "quota": p["limit"],
                "ref": str(p["ref"]),
                "portal": p.get("online") or p["source"],
                "steps": ("1) Entra en la web y elige el día; 2) paga y descarga el permiso; 3) llévalo con el DNI y guárdalo en «Cuenta», apartado «Permisos»."
                          if online else
                          "1) Llama y pregunta si la recogida está abierta, el precio y dónde se saca; 2) sácalo antes de subir; "
                          "3) llévalo con el DNI y guárdalo en «Cuenta», apartado «Permisos»."),
                "caveat": p["caveat"],
            })
        general = rules[zid]["general"]
        out[zid] = {"zone_name": zone.name, "cotos": cotos, "prohibited": "Montes quemados, de noche y fincas con cartel que lo prohíba.",
                    "summary": f"Cada coto tiene su permiso y no vale en los demás. Fuera de los cotos: {general['label'].lower()} ({general['name']})."}
    return out


def on_day(guide: Dict[str, Any], date_iso: str) -> Dict[str, Any]:
    """The guide with the link for that day, the same one as the button of the point."""
    ref = load_legal_refs().get(guide.get("ref") or "") or {}
    url = permit_link(ref, date_iso, dates.today_madrid()).get("permit_url")
    if not url or url == guide["portal"]:
        return guide
    return {**guide, "portal": url, "steps": guide["steps"].replace("1) Entra en la web y elige el día;", "1) Abre el enlace: ya lleva el día puesto;")}


def _guide(zone_id: str) -> Dict[str, Any]:
    return _guides().get(zone_id) or _NO_GUIDE


def find_matching_permit_guides(
    message: str,
    active_zone_id: str,
    point_municipality: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Find specific coto permit guide(s) mentioned in a query or selected point, falling back to active zone."""
    norm_q = _norm_text(message)
    # Strip multi-coto comarca names (normalized without hyphens/accents) so e.g.
    # "Rascafría (Valle del Lozoya - Morcuera - Canencia)" does not match Lozoya, Morcuera & Canencia.
    norm_q_clean = norm_q
    for comarca_phrase in (
        "valle del lozoya morcuera canencia",
        "valle del lozoya morcuera",
        "valle del lozoya",
    ):
        if comarca_phrase in norm_q_clean:
            stripped = norm_q_clean.replace(comarca_phrase, " ")
            if any(
                a in stripped
                for zinfo in PERMIT_GUIDE_BY_ZONE.values()
                for coto in (zinfo.get("cotos") or [])
                for a in (coto.get("aliases") or ())
            ):
                norm_q_clean = stripped

    def _match_text(text_norm: str) -> List[Dict[str, Any]]:
        found: List[Dict[str, Any]] = []
        seen = set()
        if not text_norm:
            return found
        for zid, zinfo in sorted(_guides().items(), key=lambda kv: kv[0] != active_zone_id):  # first, the comarca on screen
            for coto in zinfo.get("cotos") or []:
                aliases = coto.get("aliases") or ()
                if any(a in text_norm for a in aliases):
                    cid = coto["id"]
                    if cid not in seen:
                        seen.add(cid)
                        item = dict(coto)
                        item["zone_id"] = zid
                        item["zone_name"] = zinfo["zone_name"]
                        found.append(item)
        return found

    matched = _match_text(norm_q_clean)
    if matched:
        return matched

    if point_municipality:
        pt_matched = _match_text(_norm_text(point_municipality))
        if pt_matched:
            return pt_matched[:1]

    zinfo = _guide(active_zone_id)
    out: List[Dict[str, Any]] = []
    for coto in zinfo.get("cotos") or []:
        item = dict(coto)
        item["zone_id"] = active_zone_id
        item["zone_name"] = zinfo["zone_name"]
        out.append(item)
    return out


def _resolve_zone_engine(eng: object, zone_id: Optional[str]) -> Tuple[str, str, BoletusEngine]:
    """Return (resolved_zone_id, zone_name, BoletusEngine) for single or multi-zone engines."""
    if isinstance(eng, MultiZoneEngine):
        zid = zone_id or eng.default_zone_id
        if zid not in eng.engines:
            raise ValueError(f"Unknown zone '{zid}'. Available: {list(eng.engines.keys())}")
        z_eng = eng.engines[zid]
        z_name = eng.zones_cfg[zid].name if zid in eng.zones_cfg else getattr(z_eng.cfg, "name", zid)
        return zid, z_name, z_eng

    default_zid = getattr(eng.cfg, "zone_id", None) or VALID_ZONES[0]
    zid = zone_id or default_zid
    if zid not in VALID_ZONES and zid != default_zid:
        raise ValueError(f"Unknown zone '{zid}'. Available: {list(VALID_ZONES)}")
    z_name = getattr(eng.cfg, "name", zid)
    return zid, z_name, eng  # type: ignore[return-value]


def _extract_zone_cotos(
    zone_eng: BoletusEngine,
    user: Optional[Dict[str, Any]] = None,
    target_date_iso: Optional[str] = None,
    zone_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Summarize regulated cotos, prohibited reserves, and matching user permits for the zone."""
    fc = zone_eng.get_cotos_geojson()
    regulated: List[Dict[str, str]] = []
    prohibited: List[Dict[str, str]] = []
    seen_reg = set()
    seen_proh = set()

    for feat in fc.get("features") or []:
        props = feat.get("properties") or {}
        name = str(props.get("name") or props.get("short_name") or "").strip()
        kind = str(props.get("kind") or "")
        url = str(props.get("permit_url") or "").strip()
        if not name:
            continue
        if kind == "prohibited":
            if name not in seen_proh:
                seen_proh.add(name)
                prohibited.append({"name": name, "permit_url": url})
        elif kind == "coto":
            if name not in seen_reg:
                seen_reg.add(name)
                regulated.append({"name": name, "permit_url": url})

    check_date = target_date_iso or date.today().isoformat()
    user_permits: List[Dict[str, Any]] = []
    if user and isinstance(user.get("permits"), list):
        for p in user["permits"][:25]:
            if isinstance(p, dict):
                ok_date, status_reason = _is_permit_valid_on_date(p, check_date)
                user_permits.append({
                    "coto_name": str(p.get("coto_name") or ""),
                    "municipality": str(p.get("municipality") or ""),
                    "code": str(p.get("code") or ""),
                    "valid_from": str(p.get("valid_from") or ""),
                    "valid_to": str(p.get("valid_to") or ""),
                    "daily_quota_kg": quota_of(p),
                    "is_demo": bool(p.get("is_demo")),
                    "valid_on_target_date": ok_date,
                    "validity_note": status_reason,
                })

    zid_key = zone_id or getattr(zone_eng.cfg, "zone_id", None) or VALID_ZONES[0]
    guide = _guide(zid_key)
    return {
        "regulated_cotos": regulated,
        "prohibited_areas": prohibited,
        "user_permits": user_permits,
        "permit_guide": {
            "summary": guide["summary"],
            "prohibited": guide["prohibited"],
            "cotos": [
                {
                    "id": c["id"],
                    "name": c["name"],
                    "channel": c["channel"],
                    "fees": c["fees"],
                    "quota": c["quota"],
                    "portal": c["portal"],
                    "steps": c["steps"],
                    "caveat": c["caveat"],
                }
                for c in guide.get("cotos") or []
            ],
        },
        "general_rule": (
            "Lleva cesta de mimbre, nunca bolsa de plástico, y navaja de menos de 11 cm. No rastrilles el suelo. "
            "Lleva el DNI y el permiso, recolecta solo de día y no pases del límite de kilos."
        ),
    }


def _weather_regime_label(rain_25d_mm: float, soil_temp_c: float, soil_moisture: float) -> str:
    return plain.summary(rain_25d_mm, soil_temp_c, soil_moisture)


def build_zone_context(
    eng: object,
    zone_id: Optional[str] = None,
    date_iso: Optional[str] = None,
    species: Optional[str] = None,
    scenario: str = "autumn_bloom",
    use_live_weather: bool = False,
    lon: Optional[float] = None,
    lat: Optional[float] = None,
    user: Optional[Dict[str, Any]] = None,
    forecast_days: int = 7,
) -> Dict[str, Any]:
    """Extract real structured context from BoletusEngine for Recolector+ grounding.

    Contains only public terrain/microclimate/normative data and optional user-selected
    point coordinates. Never exposes other users' private pins or internal model weights.
    """
    user = user or {}
    resolved_species = str(species or user.get("favorite_species") or VALID_SPECIES[0]).strip()
    if resolved_species not in eng.profiles:  # type: ignore[attr-defined]
        raise ValueError(f"Unknown species '{resolved_species}'.")

    clean_date = str(date_iso or date.today().isoformat()).strip()[:10]
    try:
        dt = date.fromisoformat(clean_date)
    except ValueError:
        raise ValueError(f"Invalid ISO date '{clean_date}'. Expected YYYY-MM-DD.")

    req_zone = zone_id or user.get("favorite_zone") or None
    custom_zone: Optional[Dict[str, Any]] = None
    if req_zone and isinstance(user.get("custom_zones"), list):
        for cz in user["custom_zones"]:
            if isinstance(cz, dict) and str(cz.get("id")) == str(req_zone):
                custom_zone = cz
                break
    engine_zone_req = str(custom_zone.get("base_zone_id") or "") if custom_zone else req_zone
    zid, zone_name, zone_eng = _resolve_zone_engine(eng, engine_zone_req or None)
    if custom_zone and custom_zone.get("name"):
        zone_name = str(custom_zone["name"])
    custom_circle = (
        (float(custom_zone["center_lon"]), float(custom_zone["center_lat"]), float(custom_zone["radius_km"]))
        if custom_zone
        else None
    )
    multi = isinstance(eng, MultiZoneEngine)

    clean_scenario = str(scenario or "autumn_bloom").strip()
    live_flag = bool(use_live_weather)
    if clean_scenario == "live":
        live_flag = True
        clean_scenario = "climatology"

    # 1. Zone summary (real engine stats & legal ~500m top sectors)
    sum_kw: Dict[str, Any] = {"zone_id": zid} if multi else {}
    if custom_circle is not None:
        sum_kw["custom_circle"] = custom_circle
    summary = eng.get_summary(  # type: ignore[attr-defined]
        species=resolved_species,
        target_date=clean_date,
        scenario=clean_scenario,
        use_live_weather=live_flag,
        **sum_kw,
    )

    # 2. Evolution window (+7..10 days)
    fc_kw: Dict[str, Any] = {"zone_id": zid} if multi else {}
    if custom_circle is not None:
        fc_kw["custom_circle"] = custom_circle
    has_point = lon is not None and lat is not None and math.isfinite(float(lon)) and math.isfinite(float(lat))
    if has_point:
        fc_kw["lon"] = float(lon)
        fc_kw["lat"] = float(lat)
    forecast = eng.forecast_evolution(  # type: ignore[attr-defined]
        species=resolved_species,
        base_date=clean_date,
        days=max(3, min(int(forecast_days), 10)),
        scenario=clean_scenario,
        use_live_weather=live_flag,
        **fc_kw,
    )

    normativa = _extract_zone_cotos(zone_eng, user=user, target_date_iso=clean_date, zone_id=zid)
    raw_user_permits = normativa["user_permits"]

    # 3. Optional point inspection
    point_ctx: Optional[Dict[str, Any]] = None
    if has_point:
        insp_kw: Dict[str, Any] = {"zone_id": zid} if multi else {}
        insp = eng.inspect_point(  # type: ignore[attr-defined]
            lon=float(lon),
            lat=float(lat),
            species=resolved_species,
            target_date=clean_date,
            scenario=clean_scenario,
            use_live_weather=live_flag,
            **insp_kw,
        )
        if insp.get("in_bounds"):
            point_ctx = {
                "in_bounds": True,
                "lon": insp["lon"],
                "lat": insp["lat"],
                "zone_name": insp.get("zone_name") or zone_name,
                "suitability_pct": insp["scores"]["final_suitability_pct"],
                "static_habitat_pct": insp["scores"]["static_habitat_pct"],
                "dynamic_fruiting_pct": insp["scores"]["dynamic_fruiting_pct"],
                "limiting_factor": insp["scores"]["limiting_factor"],
                "elevation_m": insp["terrain"]["elevation_m"],
                "slope_deg": insp["terrain"]["slope_deg"],
                "aspect_deg": insp["terrain"]["aspect_deg"],
                "host_label": insp["ecology"]["host_label"],
                "soil_temp_c": insp["microclimate"]["soil_temp_c"],
                "soil_moisture_m3m3": insp["microclimate"]["soil_moisture_m3m3"],
                "api_mm": insp["microclimate"]["api_mm"],
                "legal": insp["legal"],
                "permit_access": evaluate_permit_access(
                    insp.get("legal"),
                    zone_id=zid,
                    zone_name=insp.get("zone_name") or zone_name,
                    target_date_iso=clean_date,
                    user_permits=raw_user_permits,
                    species=resolved_species,
                ),
            }
        else:
            point_ctx = {
                "in_bounds": False,
                "lon": insp.get("lon"),
                "lat": insp.get("lat"),
                "distance_km": insp.get("distance_km"),
                "nearest_zone": insp.get("nearest_zone"),
            }

    stats = summary.get("stats") or {}
    rain_25d = float(summary.get("mean_precip_25d_mm") or 0.0)
    soil_temp = float(stats.get("mean_soil_temp_c") or summary.get("ref_soil_temp_c") or 0.0)
    soil_moist = float(stats.get("mean_soil_moisture") or 0.0)
    max_suit = float(stats.get("max_suitability_pct") or 0.0)
    mean_suit = float(stats.get("mean_suitability_pct") or 0.0)
    opt_ha = float(stats.get("optimal_harvestable_ha") or 0.0)

    profile = eng.profiles[resolved_species]  # type: ignore[attr-defined]
    top_sectors = list(summary.get("top_sectors") or [])[:5]
    # Enrich top 3 sectors with host, legal coto and user permit access verification
    for s_idx in range(min(3, len(top_sectors))):
        sec = top_sectors[s_idx]
        try:
            s_insp = zone_eng.inspect_point(
                lon=float(sec["lon"]),
                lat=float(sec["lat"]),
                species=resolved_species,
                target_date=clean_date,
                scenario=clean_scenario,
                use_live_weather=live_flag,
            )
            if s_insp.get("in_bounds"):
                sec_copy = dict(sec)
                leg = s_insp.get("legal") or {}
                sec_copy["host_label"] = s_insp["ecology"]["host_label"]
                sec_copy["legal_zone_id"] = int(leg.get("zone_id", 2))
                sec_copy["legal_label"] = leg.get("label", "")
                if leg.get("municipality"):
                    sec_copy["municipality"] = leg["municipality"]
                if leg.get("permit_url"):
                    sec_copy["permit_url"] = leg["permit_url"]
                if s_insp.get("crowd"):
                    sec_copy["crowd"] = s_insp["crowd"]["label"]
                sec_copy["permit_access"] = evaluate_permit_access(
                    leg,
                    zone_id=zid,
                    zone_name=zone_name,
                    target_date_iso=clean_date,
                    user_permits=raw_user_permits,
                    species=resolved_species,
                )
                top_sectors[s_idx] = sec_copy
        except Exception:
            pass

    window_days = [
        {
            "date": d["date"],
            "day_offset": d["day_offset"],
            "max_suitability_pct": d["max_suitability_pct"],
            "mean_suitability_pct": d["mean_suitability_pct"],
            "precip_mm": d["precip_mm"],
            "temp_min_c": d.get("temp_min_c"),
            "soil_temp_c": d["soil_temp_c"],
            "optimal_harvestable_ha": d["optimal_harvestable_ha"],
            **({"prohibido_ese_dia": True} if d.get("closed") else {}),
        }
        for d in (forecast.get("days") or [])
    ]

    sp_legal_cue = species_legal_cue(resolved_species, profile=profile)
    if sp_legal_cue:
        normativa = dict(normativa)
        normativa["species_rule"] = sp_legal_cue

    return {
        "zone_id": zid,
        "zone_name": zone_name,
        "date": clean_date,
        "weekday_es": WEEKDAYS_ES[dt.weekday()],
        "month_name_es": MONTH_NAMES_ES[dt.month],
        "species": resolved_species,
        "species_name": profile["scientific_name"],
        "species_common_name": profile.get("common_name", resolved_species),
        "species_habitat": profile.get("habitat", ""),
        "species_season": profile.get("season", ""),
        "temporada": {"fuera_de_temporada": is_off_season(dt.timetuple().tm_yday, profile),
                      "en_pruebas": profile.get("validation_stage") == "modelo_ecologico"},
        "min_cap_cm": profile.get("min_cap_cm"),
        "species_legal_cue": sp_legal_cue,
        "scenario": "live" if live_flag else clean_scenario,
        "weather_source": summary.get("weather_source", clean_scenario),
        "metrics": {
            "max_suitability_pct": round(max_suit, 1),
            "mean_suitability_pct": round(mean_suit, 1),
            "optimal_harvestable_ha": round(opt_ha, 1),
            "rain_25d_mm": round(rain_25d, 1),
            "soil_temp_c": round(soil_temp, 1),
            "soil_moisture_m3m3": round(soil_moist, 3),
        },
        "weather_summary": _weather_regime_label(rain_25d, soil_temp, soil_moist),
        "top_sectors": top_sectors,
        "forecast": {
            "trend_label": forecast.get("trend_label", ""),
            "peak_day": forecast.get("peak_day"),
            "days": window_days,
        },
        "point": point_ctx,
        "normativa": normativa,
        **({"dia_cerrado": summary["closed_day"]} if summary.get("closed_day") else {}),
    }

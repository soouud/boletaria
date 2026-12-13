"""Context Builder: extracts real, grounded geospatial, microclimate & legal data from BoletusEngine."""

from datetime import date
import math
import re
from typing import Any, Dict, List, Optional, Tuple
import unicodedata

from ..account.store import VALID_SPECIES, VALID_ZONES
from ..model.engine import BoletusEngine, MultiZoneEngine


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


def evaluate_permit_access(
    legal_info: Optional[Dict[str, Any]],
    *,
    zone_id: str,
    zone_name: str,
    target_date_iso: str,
    user_permits: List[Dict[str, Any]],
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
            "label_es": "Recolección prohibida",
            "detail_es": f"Zona estrictamente prohibida ({area}): no se permite recolectar ni siquiera con permiso municipal.",
            "matching_permit": None,
        }

    if legal_id != 1:
        return {
            "status": "free_access",
            "can_access": True,
            "requires_permit": False,
            "municipality": municipality,
            "permit_url": permit_url,
            "label_es": "Acceso libre (sin coto regulado)",
            "detail_es": "Terreno fuera de coto regulado de pago; respeta la normativa forestal general y posibles bandos municipales.",
            "matching_permit": None,
        }

    # Regulated coto (legal_id == 1): cross-check user's saved permits
    matched_active: Optional[Dict[str, Any]] = None
    matched_expired: Optional[Tuple[Dict[str, Any], str]] = None
    for p in user_permits or []:
        if not isinstance(p, dict):
            continue
        if not _permit_matches_coto(p, municipality, zone_id, zone_name):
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
        quota = float(matched_active.get("daily_quota_kg") or 5.0)
        demo_suffix = " (permiso de demostración)" if matched_active.get("is_demo") else ""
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
                f"(código {code}{vt_txt}, cupo {quota:.0f} kg/día){demo_suffix}."
            ),
            "matching_permit": {
                "coto_name": str(matched_active.get("coto_name") or ""),
                "municipality": str(matched_active.get("municipality") or ""),
                "code": code,
                "valid_from": str(matched_active.get("valid_from") or ""),
                "valid_to": vt,
                "daily_quota_kg": quota,
                "is_demo": bool(matched_active.get("is_demo")),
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
                f"Tu permiso de «{exp_p.get('coto_name', coto_label)}» ({code}) no cubre el {target_date_iso} "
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
    url_txt = f" Portal oficial: {permit_url}" if permit_url else ""
    return {
        "status": "permit_required_missing",
        "can_access": False,
        "requires_permit": True,
        "municipality": coto_label,
        "permit_url": permit_url,
        "label_es": "Requiere permiso de coto (no consta en tu cartera)",
        "detail_es": (
            f"Este punto pertenece al coto regulado de {coto_label} y no consta ningún permiso vigente en tu cartera "
            f"para el {target_date_iso}.{note_txt}{url_txt}"
        ),
        "matching_permit": None,
    }


WEEKDAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTH_NAMES_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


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
                    "daily_quota_kg": float(p.get("daily_quota_kg") or 5.0),
                    "is_demo": bool(p.get("is_demo")),
                    "valid_on_target_date": ok_date,
                    "validity_note": status_reason,
                })

    return {
        "regulated_cotos": regulated,
        "prohibited_areas": prohibited,
        "user_permits": user_permits,
        "general_rule": (
            "Lleva cesta de mimbre aireada, navaja limpia sin remover el mantillo, "
            "respeta el cupo diario en kg del coto y evita por completo Parques Nacionales y reservas prohibidas."
        ),
    }


def _weather_regime_label(rain_25d_mm: float, soil_temp_c: float, soil_moisture: float) -> str:
    """Summarize hydro-thermal field state in concise forest-engineering terms."""
    parts: List[str] = []
    if rain_25d_mm >= 45.0:
        parts.append("lluvia antecedente abundante")
    elif rain_25d_mm >= 22.0:
        parts.append("lluvia antecedente moderada")
    else:
        parts.append("déficit de lluvia reciente")

    if soil_temp_c < 5.0:
        parts.append("suelo frío / riesgo de helada")
    elif soil_temp_c <= 17.5:
        parts.append("temperatura edáfica en rango productivo")
    else:
        parts.append("suelo todavía cálido")

    if soil_moisture >= 0.25:
        parts.append("humedad de mantillo alta")
    elif soil_moisture >= 0.17:
        parts.append("humedad moderada")
    else:
        parts.append("mantillo seco")
    return ", ".join(parts)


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
    zid, zone_name, zone_eng = _resolve_zone_engine(eng, req_zone)
    multi = isinstance(eng, MultiZoneEngine)

    clean_scenario = str(scenario or "autumn_bloom").strip()
    live_flag = bool(use_live_weather)
    if clean_scenario == "live":
        live_flag = True
        clean_scenario = "climatology"

    # 1. Zone summary (real engine stats & legal ~500m top sectors)
    sum_kw: Dict[str, Any] = {"zone_id": zid} if multi else {}
    summary = eng.get_summary(  # type: ignore[attr-defined]
        species=resolved_species,
        target_date=clean_date,
        scenario=clean_scenario,
        use_live_weather=live_flag,
        **sum_kw,
    )

    # 2. Evolution window (+7..10 days)
    fc_kw: Dict[str, Any] = {"zone_id": zid} if multi else {}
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

    normativa = _extract_zone_cotos(zone_eng, user=user, target_date_iso=clean_date)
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
                sec_copy["permit_access"] = evaluate_permit_access(
                    leg,
                    zone_id=zid,
                    zone_name=zone_name,
                    target_date_iso=clean_date,
                    user_permits=raw_user_permits,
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
            "soil_temp_c": d["soil_temp_c"],
            "optimal_harvestable_ha": d["optimal_harvestable_ha"],
        }
        for d in (forecast.get("days") or [])
    ]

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
    }

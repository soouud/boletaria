"""Context Builder: extracts real, grounded geospatial, microclimate & legal data from BoletusEngine."""

from datetime import date
from typing import Any, Dict, List, Optional, Tuple
import math

from ..account.store import VALID_SPECIES, VALID_ZONES
from ..model.engine import BoletusEngine, MultiZoneEngine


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


def _extract_zone_cotos(zone_eng: BoletusEngine, user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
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

    user_permits: List[Dict[str, Any]] = []
    if user and isinstance(user.get("permits"), list):
        for p in user["permits"][:6]:
            if isinstance(p, dict):
                user_permits.append({
                    "coto_name": str(p.get("coto_name") or ""),
                    "municipality": str(p.get("municipality") or ""),
                    "code": str(p.get("code") or ""),
                    "valid_from": str(p.get("valid_from") or ""),
                    "valid_to": str(p.get("valid_to") or ""),
                    "daily_quota_kg": float(p.get("daily_quota_kg") or 5.0),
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
    # Enrich top sector #1 with host/legal context if available
    if top_sectors:
        s0 = top_sectors[0]
        try:
            s0_insp = zone_eng.inspect_point(
                lon=float(s0["lon"]),
                lat=float(s0["lat"]),
                species=resolved_species,
                target_date=clean_date,
                scenario=clean_scenario,
                use_live_weather=live_flag,
            )
            if s0_insp.get("in_bounds"):
                s0 = dict(s0)
                s0["host_label"] = s0_insp["ecology"]["host_label"]
                s0["legal_label"] = s0_insp["legal"]["label"]
                if s0_insp["legal"].get("municipality"):
                    s0["municipality"] = s0_insp["legal"]["municipality"]
                top_sectors[0] = s0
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
        "normativa": _extract_zone_cotos(zone_eng, user=user),
    }

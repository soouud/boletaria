"""Unified prediction engine, point diagnostics, and WebMercator 3D/layer tile renderer."""

import calendar as _calendar
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, datetime, timedelta
from functools import partial
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import threading
import time
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple
import numpy as np
from PIL import Image
from scipy.ndimage import (
    binary_closing,
    binary_erosion,
    binary_opening,
    distance_transform_edt,
    gaussian_filter,
    label as nd_label,
    maximum_filter,
)

from .. import closed_days
from ..config import DATA_DIR, PilotConfig, ZoneConfig, load_pilot_config, load_species_profiles, load_zones_config
from ..geo.crs import tile_bounds_wgs84, tile_pixel_lonlat, utm30n_to_wgs84, wgs84_to_utm30n
from ..geo.io import GridSpec, load_raster_stack, sample_bilinear
from ..geo.legal_official import (
    REF_PUBLIC_FOREST,
    REF_UNLISTED,
    REF_UNVERIFIED_BAN,
    is_autumn,
    load_legal_refs,
)
from ..geo.pilot_data import HOST_LABELS_ES, LEGAL_LABELS_ES
from ..geo.solar import compute_instant_illumination
from ..permit_links import permit_link, permit_plan
from ..weather.aemet import (
    AEMETClient,
    fetch_aemet_daily_summary,
    fetch_zone_station_days,
    fuse_aemet_with_open_meteo,
    get_aemet_key_expiry,
)
from ..weather.downscale import downscale_microclimate, rule_maps, shock_maps, species_signals, terrain_terms, weather_maps
from ..weather.open_meteo import (
    DailyWeatherSeries,
    apply_orographic_forecast_calibration,
    build_monthly_climatology_series,
    soil_offset_c,
    build_scenario_series,
    fetch_open_meteo_series,
    load_ai_ensemble_divergence,
)
from ..weather.store import WeatherHistoryStore
from . import crowding
from .findings import FindingsStore, active_findings, findings_key
from . import shadow, when_blend
from .map_memory import MapCache
from .suitability import compute_dynamic_fruiting, compute_static_habitat, frost_guard, wind_guard


def _resolve_permit_info(zone_id: str, lon: float, lat: float, legal_id: int) -> Dict[str, Any]:
    """Return official municipal permit portal & note for regulated coto points."""
    if legal_id == 0:
        if zone_id == "sierra_rincon":
            return {
                "municipality": "Montejo de la Sierra (Hayedo)",
                "permit_url": "https://www.sierradelrincon.org",
                "permit_label": "Consultar normativa Reserva Sierra del Rincón",
                "permit_note": "Recolección totalmente prohibida en el Hayedo de Montejo.",
            }
        return {
            "municipality": "Parque Nacional Sierra de Guadarrama",
            "permit_url": "https://www.parquenacionalsierraguadarrama.es",
            "permit_label": "Consultar normativa Parque Nacional",
            "permit_note": "Zona de Reserva / Uso Restringido: recolección prohibida.",
        }

    if legal_id != 1:
        return {}

    if zone_id == "guadarrama_lozoya":
        if lat < 40.85:
            return {
                "municipality": "Miraflores de la Sierra",
                "permit_url": "https://www.mirafloresdelasierra.es",
                "permit_label": "Web Ayto. Miraflores de la Sierra",
                "permit_note": "Foráneos: 5 €/día (hasta 10 kg). Busca 'Aprovechamiento micológico' en la web, o presencial con tarjeta en Oficina de Recaudación / Punto de Información Turística (fines de semana).",
            }
        if lon >= -3.80 and lat < 40.91:
            return {
                "municipality": "Canencia",
                "permit_url": "https://canencia.sedelectronica.es/",
                "permit_label": "Sede Electrónica de Canencia",
                "permit_note": "No tiene compra rápida: requiere instancia en Sede Electrónica (certificado digital) + tasa, o consultar el tablón/bandos de temporada en canencia.es.",
            }
        if lon >= -3.82 and lat >= 40.91:
            return {
                "municipality": "Lozoya",
                "permit_url": "https://www.lozoya.es",
                "permit_label": "Web Ayto. de Lozoya (Coto Micológico)",
                "permit_note": "Sin compra online para visitantes: el permiso diario se saca presencialmente en puntos autorizados del municipio. Consulta la sección 'Coto Micológico'.",
            }
        return {
            "municipality": "Rascafría",
            "permit_url": "https://www.rascafria.org/informacion-micologica/",
            "permit_label": "Información y permiso diario — Ayto. de Rascafría",
            "permit_note": "Permiso recreativo diario online con QR (hasta 10 kg/día) o presencial en la Oficina de Turismo (fines de semana).",
        }

    if zone_id == "alto_guadarrama":
        return {
            "municipality": "Cercedilla / Entorno Guadarrama",
            "permit_url": "https://setaspedrizasanblas.es",
            "permit_label": "Consultar permisos cotos Sierra de Guadarrama",
            "permit_note": "Verifica el coto municipal exacto (Cercedilla / La Pedriza–Hoya de San Blas) antes de salir.",
        }

    if zone_id == "sierra_rincon":
        return {
            "municipality": "Sierra del Rincón",
            "permit_url": "https://www.sierradelrincon.org",
            "permit_label": "Consultar normativa — Reserva Sierra del Rincón",
            "permit_note": "Confirma la ordenanza municipal vigente (Puebla / Montejo / La Hiruela).",
        }

    if zone_id == "sierra_oeste":
        return {
            "municipality": "Rozas de Puerto Real",
            "permit_url": "https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales",
            "permit_label": "Consultar normativa forestal — Comunidad de Madrid",
            "permit_note": "Verifica posibles bandos municipales en el Castañar de Rozas de Puerto Real.",
        }

    if zone_id == "soria_pinar_grande":
        return {
            "municipality": "Parque Micológico Montes de Soria",
            "permit_url": "https://permisos.micologiacyl.es",
            "permit_label": "Obtener permiso — Montes de Soria (PMSO-50.001)",
            "permit_note": "Permiso recreativo foráneo ~10 EUR/2 días (máx. 5 kg/día). Independiente del coto Pinares de Urbión.",
        }

    if zone_id == "soria_urbion":
        return {
            "municipality": "Pinares de Urbión (Vinuesa / Covaleda / Duruelo)",
            "permit_url": "https://pinaresdeurbion.es",
            "permit_label": "Obtener permiso — Coto Pinares de Urbión",
            "permit_note": "Coto gestionado aparte de Montes de Soria (máx. 5 kg/día). Zona restringida en circo de la Laguna Negra.",
        }

    if zone_id == "segovia_montes":
        return {
            "municipality": "Montes de Segovia / Valsaín",
            "permit_url": "https://www.micocyl.es",
            "permit_label": "Obtener permiso — Micocyl (SG-50002 / SG-50005)",
            "permit_note": "Montes de Segovia: 5 EUR/día, 8 EUR/2 días (5 kg/día). Montes de Valsaín exige pase propio OAPN en reservasparquesnacionales.es.",
        }

    if zone_id == "avila_gredos":
        return {
            "municipality": "Sierra de Gredos / El Tiemblo (Ávila)",
            "permit_url": "https://www.micocyl.es",
            "permit_label": "Obtener permiso — Micocyl Ávila (AV-50003 / AV-50006)",
            "permit_note": "Permiso recreativo foráneo ~5 EUR/día · ~30 EUR temporada (máx. 5 kg/día). Revisar control de acceso en Castañar de El Tiemblo en otoño.",
        }

    return {}


# Official forest-map species codes whose host class label would name a different tree
_TREE_NAMES_ES = {
    22: "Pinar de pino negro (Pinus uncinata)",
    23: "Pinar de pino piñonero (Pinus pinea)",
    24: "Pinar de pino carrasco (Pinus halepensis)",
    25: "Pinar de pino laricio (Pinus nigra)",
    26: "Pinar de pino resinero (Pinus pinaster)",
    41: "Robledal (Quercus robur)",
    42: "Robledal (Quercus petraea)",
    44: "Quejigar (Quercus faginea)",
    46: "Alcornocal (Quercus suber)",
}

_OPEN_HABITAT_FALLBACK_LABELS_ES = {
    0: "No apto (urbano, agua, roquedo, regadío o bosque cerrado)",
    1: "Pastizal seco / herbazal (hábitat óptimo de Eryngium campestre)",
    2: "Pastizal-matorral / erial / barbecho abierto",
    3: "Dehesa o arbolado claro (FCC < 35 %)",
    4: "Prado fresco / pastizal subalpino",
}

_SPECIES_SOIL_RAMPS_CACHE: Optional[Dict[str, Tuple[float, float, float, float]]] = None
_FRUITING_RULE_SPECIES_CACHE: Optional[Tuple[str, ...]] = None


def _get_fruiting_rule_species() -> Tuple[str, ...]:
    """Species whose dynamic fruiting uses a smooth `fruiting_rule` Gaussian (no soil-temp cutoff cliff)."""
    global _FRUITING_RULE_SPECIES_CACHE
    if _FRUITING_RULE_SPECIES_CACHE is not None:
        return _FRUITING_RULE_SPECIES_CACHE
    try:
        profiles = load_species_profiles()
        found = tuple(sp_key for sp_key, prof in profiles.items() if prof.get("fruiting_rule"))
        _FRUITING_RULE_SPECIES_CACHE = found
        return found
    except Exception:
        return ()


def _get_species_soil_ramps() -> Dict[str, Tuple[float, float, float, float]]:
    """Load soil-temperature trapezoidal ramps (min, opt_low, opt_high, max) for all configured species."""
    global _SPECIES_SOIL_RAMPS_CACHE
    if _SPECIES_SOIL_RAMPS_CACHE is not None:
        return _SPECIES_SOIL_RAMPS_CACHE
    fallback: Dict[str, Tuple[float, float, float, float]] = {
        "pinophilus": (4.0, 9.5, 17.5, 22.5),
        "edulis": (5.0, 11.5, 19.5, 25.0),
        "reticulatus": (8.5, 14.5, 22.5, 27.0),
        "aereus": (9.0, 15.5, 23.5, 28.0),
    }
    try:
        profiles = load_species_profiles()
        ramps: Dict[str, Tuple[float, float, float, float]] = dict(fallback)
        for sp_key, prof in profiles.items():
            st = prof.get("soil_temp_c") or {}
            if all(k in st for k in ("min", "opt_low", "opt_high", "max")):
                ramps[sp_key] = (
                    float(st["min"]),
                    float(st["opt_low"]),
                    float(st["opt_high"]),
                    float(st["max"]),
                )
        _SPECIES_SOIL_RAMPS_CACHE = ramps
        return ramps
    except Exception:
        return fallback


# Where to ask about pixels without an official source, outside the National Park's surroundings
_LEGAL_HELP_URLS = {
    "sierra_rincon": "https://www.sierradelrincon.org",
    "sierra_oeste": "https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales",
    "soria_pinar_grande": "https://www.micologiacyl.es",
    "soria_urbion": "https://www.micologiacyl.es",
    "avila_gredos": "https://www.micologiacyl.es",
    "cantalojas_galve": "https://docm.jccm.es/docm/descargarArchivo.do?ruta=2016/11/21/pdf/2016_12542.pdf&tipo=rutaDocm",
    "burgos_pinares": "https://www.micologiacyl.es",
    "rioja_cameros": "https://www.larioja.org/medio-ambiente/es/gestion-forestal/aprovechamiento-setas/contenido/prohibiciones-generales",
}


GOOD_DAY = 0.55  # same threshold as the «optimal hectares» of the summary
PRIOR_RAIN_DAYS = 16  # rain kept before the 29-day window: together, the 45 days níscalo responds to

_AEMET_LIVE_TIMEOUT_SECS = 4.0
_LIVE_EDITION_SECS, _LIVE_RETRY_SECS = 1200.0, 180.0


def live_edition() -> str:
    """Part of the key of everything computed from live weather: a new one every 20 minutes, or every 3 while the
    weather service has been failing.

    Without it a process kept until its last day what it loaded before the morning sync, or during a network cut.
    """
    if OPEN_METEO_PAUSE.failed_within(_LIVE_EDITION_SECS):
        return f"live-reintento{int(time.time() // _LIVE_RETRY_SECS)}"
    return f"live{int(time.time() // _LIVE_EDITION_SECS)}"


class _Pause:
    """Stops asking a weather service that does not answer, so that pages never wait for it one zone after another."""

    def __init__(self, seconds: float, zones_to_stop_all: int = 1):
        self.seconds, self.zones_to_stop_all = seconds, zones_to_stop_all
        self._lock = threading.Lock()
        self._until: Dict[str, float] = {}
        self._last_failure = -float("inf")

    def failed_within(self, seconds: float) -> bool:
        return time.monotonic() - self._last_failure < seconds

    def active(self, zone_id: str) -> bool:
        now = time.monotonic()
        with self._lock:
            self._until = {z: t for z, t in self._until.items() if t > now}
            return zone_id in self._until or len(self._until) >= self.zones_to_stop_all

    def failed(self, zone_id: str) -> None:
        with self._lock:
            self._last_failure = time.monotonic()
            self._until[zone_id] = self._last_failure + self.seconds

    def clear(self) -> None:
        with self._lock:
            self._until.clear()
            self._last_failure = -float("inf")


# One zone whose stations are down says nothing about the rest; two in a row say the service is down
AEMET_PAUSE = _Pause(600.0, zones_to_stop_all=2)
OPEN_METEO_PAUSE = _Pause(120.0)


def _weather_key(w: DailyWeatherSeries) -> str:
    """The weather itself as a cache key: two equal series share their maps, and a corrected one never gets old maps."""
    prior = w.prior_precip_mm if len(w.precip_mm) < 29 else None  # only used to complete the last 29 days
    parts = (w.precip_mm, w.temp_2m_c, w.temp_min_c, w.soil_temp_c, w.soil_moisture, w.wind_kmh, w.et0_mm, prior)
    h = hashlib.sha256(repr(float(w.ref_elevation_m)).encode())
    for a in parts:
        h.update(b"-" if a is None else np.asarray(a, dtype=np.float64).tobytes() + b"|")
    return h.hexdigest()


def _doy_to_solar_key(target_date: str) -> Tuple[int, str]:
    d = date.fromisoformat(target_date)
    doy = d.timetuple().tm_yday
    if 65 <= doy <= 210:
        return doy, "solar_spring_late"
    if 211 <= doy <= 269:
        return doy, "solar_early_autumn"
    if 270 <= doy <= 304:
        return doy, "solar_mid_autumn"
    return doy, "solar_late_autumn"


def _thermal_cliff_uncertainty(
    base_spread_pct: float,
    conf_level: str,
    conf_label: str,
    soil_temp_c: float,
    temp_min_c: float,
    species: str,
    day_offset: int,
    primary_pct: float = 50.0,
) -> Tuple[float, str, str]:
    """Widen forecast confidence band when soil_temp sits on a non-linear physiological
    cliff (species soil-temp cutoff ramp in suitability.py).

    Note: `temp_min_c` is retained in the signature for API/caller compatibility, but nocturnal
    air_temp_min_c is NOT used in suitability.py's fruiting equations and therefore does not
    artificially widen suitability bands (frost risk is reported separately via `_classify_frost_risk`).
    Zero effect in mild autumn conditions (e.g. T_soil 11-18 C) or deep dormancy (`primary_pct < 1.5`).
    """
    _ = temp_min_c  # Frost risk is reported separately; suitability.py uses soil_temp_c only
    sp = float(base_spread_pct)
    lvl = str(conf_level)
    lbl = str(conf_label)

    if day_offset <= 0:
        return sp, lvl, lbl

    # Deep dormancy / zero-potential winter days must not emit inflated [0%, 18%] bands
    if primary_pct < 1.5:
        return min(sp, 2.5), lvl, lbl

    # Species using a smooth air-temperature `fruiting_rule` Gaussian have no soil-temp cutoff cliff
    if species in _get_fruiting_rule_species():
        return sp, lvl, lbl

    # Typical mountain forecast soil-temperature uncertainty by horizon
    dt = 0.7 if day_offset <= 3 else 0.9

    # Species lower/upper soil-temp physiological ramp (a = hard zero cutoff, b = optimum start)
    soil_ramps = _get_species_soil_ramps()
    a, b, c, d = soil_ramps.get(species, (5.0, 11.5, 19.5, 25.0))

    def _strap(t: float) -> float:
        if t <= a or t >= d:
            return 0.0
        if t >= b and t <= c:
            return 1.0
        if t < b:
            return 0.5 * (1.0 - float(np.cos(np.pi * (t - a) / (b - a))))
        return 0.5 * (1.0 - float(np.cos(np.pi * (d - t) / (d - c))))

    # Soil-temp sensitivity (+/- dt) and Liebig cutoff crossing
    mu_hi = _strap(soil_temp_c + dt)
    mu_lo = _strap(soil_temp_c - dt)
    soil_swing_pts = abs(mu_hi - mu_lo) * 22.0
    if (soil_temp_c - dt) <= a < (soil_temp_c + dt):
        # Straddling the hard zero physiological gate amplifies non-linear jumps
        prox = max(0.0, 1.0 - abs(soil_temp_c - a) / max(dt, 0.1))
        soil_swing_pts = max(soil_swing_pts, 11.0 + 7.0 * prox)

    if soil_swing_pts >= 3.0:
        sp = min(28.0, max(sp, soil_swing_pts, sp + 0.55 * soil_swing_pts))
        if sp >= 11.0:
            lvl, lbl = "baja", "Baja"
        elif sp >= 6.5 and lvl == "alta":
            lvl, lbl = "media", "Media"

    return sp, lvl, lbl


_CONFIDENCE_LABELS = {"alta": "Alta", "media": "Media", "baja": "Baja"}


def _classify_frost_risk(tmin_c: float, valley_inv_c: float = 0.0) -> Dict[str, Any]:
    """Classify nocturnal frost risk for a terrain pixel or zone (public-safe, integer-rounded)."""
    valley_inv = bool(valley_inv_c <= -0.5)
    if tmin_c <= 0.0:
        level, label = "alto", "Riesgo alto de helada nocturna"
    elif tmin_c <= 2.5:
        level, label = "moderado", "Posible helada débil nocturna"
    else:
        level, label = "bajo", "Sin riesgo de helada"
    return {
        "level": level,
        "label": label,
        "temp_min_c": int(round(tmin_c)),
        "valley_inversion": valley_inv,
    }


def _classify_weather_mode(raw_source: str) -> str:
    """Map internal meteorological source string to a safe, coarse mode enum (no provider/model names)."""
    s = str(raw_source or "").strip().lower()
    if not s or "scenario:" in s:
        return "scenario"
    if "weather-store-partial" in s:
        return "partial_offline"
    if "climatolog" in s:
        return "climatology"
    has_aemet = "aemet" in s
    if "weather-store-cached" in s or "weather-store-observed" in s:
        return "cache_aemet" if has_aemet else "cache_no_aemet"
    if "open-meteo" in s or has_aemet or "ai-ensemble" in s:
        return "live_aemet" if has_aemet else "live_no_aemet"
    return "climatology"


def is_forecast_source(raw_source: Any) -> bool:
    """Whether a live series is really a forecast, and not the usual weather that stands in when no service answers."""
    s = str(raw_source or "").lower()
    return bool(s) and "climatolog" not in s and "scenario:" not in s


def _public_weather_source_label(raw_source: str) -> str:
    """Map internal weather tags (e.g. aemet+open-meteo-live+aifs) to a clean public Spanish label."""
    s = str(raw_source or "").strip().lower()
    mode = _classify_weather_mode(s)
    if mode == "live_aemet":
        return "Estaciones oficiales AEMET + previsión combinada"
    if mode == "live_no_aemet":
        return "Previsión meteorológica combinada"
    if mode == "cache_aemet":
        return "Histórico observado (AEMET · caché local)"
    if mode == "cache_no_aemet":
        return "Histórico observado (caché local)"
    if mode == "partial_offline":
        return "Pasado observado + serie climática"
    if mode == "climatology":
        if s.startswith("era5-"):
            years = {"-2y-": "2024 y 2025", "-5y-": "de 2021 a 2025"}
            return f"Años reales {next((v for k, v in years.items() if k in s), 'de 2016 a 2025')} (ERA5, Copernicus)"
        if "-2y-" in s:
            return "Serie histórica AEMET (últimos 2 años)"
        if "-5y-" in s:
            return "Serie histórica AEMET (últimos 5 años)"
        if "-10y-" in s:
            return "Serie histórica AEMET (últimos 10 años)"
        return "Serie climática histórica AEMET"
    if "autumn_bloom" in s:
        return "Simulación · Otoño óptimo"
    if "early_warm_storm" in s:
        return "Simulación · Tormenta de verano"
    if "dry_windy" in s:
        return "Simulación · Sequía y viento"
    if "late_frost" in s:
        return "Simulación · Helada tardía"
    return "Simulación meteorológica"


def _score_to_tier(score_0_1: float) -> Dict[str, Any]:
    """Quantize a normalized [0, 1] component score into a 5-tier qualitative state for public API."""
    pct = float(score_0_1) * 100.0
    if pct >= 80.0:
        return {"tier": "Óptimo", "level": 5}
    if pct >= 60.0:
        return {"tier": "Alto", "level": 4}
    if pct >= 40.0:
        return {"tier": "Medio", "level": 3}
    if pct >= 20.0:
        return {"tier": "Límite", "level": 2}
    return {"tier": "Desfavorable", "level": 1}


def _round_to_bin(val: float, step: float = 5.0) -> int:
    """Round a non-negative physical metric to a coarse bin width (default 5 mm)."""
    return int(max(0, round(float(val) / step) * step))


def _colorize_lut(norm: np.ndarray, stops: List[Tuple[float, Tuple[int, int, int, int]]]) -> np.ndarray:
    """Vectorized RGBA color ramp interpolation for values in [0, 1]."""
    v = np.clip(norm, 0.0, 1.0)
    rgba = np.zeros((*v.shape, 4), dtype=np.uint8)
    for idx in range(len(stops) - 1):
        v0, c0 = stops[idx]
        v1, c1 = stops[idx + 1]
        mask = (v >= v0) & (v <= v1 if idx == len(stops) - 2 else v < v1)
        if not np.any(mask):
            continue
        t = (v[mask] - v0) / max(v1 - v0, 1e-6)
        for ch in range(4):
            rgba[mask, ch] = np.clip(c0[ch] + t * (c1[ch] - c0[ch]), 0, 255).astype(np.uint8)
    return rgba


_SUITABILITY_STOPS = [
    (0.00, (0, 0, 0, 0)),
    (0.005, (140, 114, 58, 82)),
    (0.15, (217, 155, 38, 150)),
    (0.40, (234, 88, 12, 188)),
    (0.70, (16, 185, 129, 215)),
    (1.00, (5, 245, 175, 238)),
]

_MOISTURE_STOPS = [
    (0.00, (180, 83, 9, 170)),
    (0.35, (234, 179, 8, 170)),
    (0.60, (34, 197, 94, 185)),
    (0.82, (14, 165, 233, 200)),
    (1.00, (37, 99, 235, 220)),
]

_TEMP_STOPS = [
    (0.00, (59, 130, 246, 185)),
    (0.35, (16, 185, 129, 175)),
    (0.65, (245, 158, 11, 185)),
    (1.00, (220, 38, 38, 205)),
]

_SOLAR_STOPS = [
    (0.00, (15, 23, 42, 200)),
    (0.40, (71, 85, 105, 150)),
    (0.70, (250, 204, 21, 170)),
    (1.00, (249, 115, 22, 205)),
]


PERSONAL_LAYERS = ("suitability", "static_habitat")  # the only map layers a user's findings change


def _local_day(updated_at: Any) -> str:
    """Calendar day, on this server's clock (Madrid), of a UTC time stamp of the store."""
    try:
        return datetime.fromisoformat(str(updated_at).replace("Z", "+00:00")).astimezone().date().isoformat()
    except ValueError:
        return ""


class _ReadableStore:
    """The weather store when it may be down: a failed read means «nothing stored», not a broken page."""

    _EMPTY = {"load_rows": dict, "get_missing_observed_span": lambda: ("", ""), "with_measured_days": dict}

    def __init__(self, store: WeatherHistoryStore):
        self._store = store

    def __getattr__(self, name: str) -> Any:
        def call(*args: Any, **kwargs: Any) -> Any:
            try:
                return getattr(self._store, name)(*args, **kwargs)
            except Exception:
                return self._EMPTY.get(name, lambda: None)()

        return call


class OutOfCoverage(ValueError):
    """The user drew a zone where there is no map. It used to get the scores of a whole other comarca under its own name."""

    code = "fuera_de_cobertura"

    def __init__(self) -> None:
        super().__init__("Tu zona queda fuera de las comarcas que cubrimos.")


ALLOWED_CONTOUR_STEPS_M = (50, 100, 200)


def normalize_contour_step_m(step_m: int) -> int:
    """Snap any requested contour interval to the closest allowed step in {50, 100, 200}."""
    val = int(step_m)
    return min(ALLOWED_CONTOUR_STEPS_M, key=lambda allowed: (abs(allowed - val), allowed))


class BoletusEngine:
    """High-level geospatial suitability engine with caching and tile rendering."""

    def __init__(
        self,
        pilot_dir: Optional[Path] = None,
        cfg: Optional[PilotConfig] = None,
        findings_store: Optional[FindingsStore] = None,
        weather_store: Optional[WeatherHistoryStore] = None,
    ):
        self.cfg = cfg or load_pilot_config()
        self.profiles = load_species_profiles()
        self.pilot_dir = pilot_dir or (DATA_DIR / "pilot_guadarrama")
        self.grid, self.static = load_raster_stack(self.pilot_dir)
        self.findings_store = findings_store

        self._cache_lock = threading.Lock()
        self._weather_store = weather_store if weather_store is not None else WeatherHistoryStore()
        self._typical_cache = MapCache(max_items=10, lives=3)
        self._usual_spots: "OrderedDict[Tuple[Any, ...], Tuple[float, float, float, float]]" = OrderedDict()
        self._weather_cache: Dict[str, DailyWeatherSeries] = {}
        self._static_cache = MapCache()
        self._result_cache = MapCache()
        # The personal layer sits on top of the shared result and never replaces it
        self._personal_cache = MapCache()
        self._weather_maps = MapCache()  # keyed by the weather itself: it never needs emptying
        self._sun_cache = MapCache()
        self._terrain_tile_cache = MapCache()
        self._layer_tile_cache = MapCache()
        self._forecast_cache: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
        self._improving_cache: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
        self._hist_multiyear_cache: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
        self._cotos_geojson_cache: Optional[Dict[str, Any]] = None
        self._weekday_refs_cache: Optional[Dict[int, Dict[str, Any]]] = None
        self._contours_geojson_cache: Dict[int, Dict[str, Any]] = {}
        self._weather_fetch_lock = threading.Lock()
        self._months_pause_until = -float("inf")

    def invalidate_cache(self) -> None:
        with self._cache_lock:
            self._weather_cache.clear()
            self._result_cache.clear()
            self._personal_cache.clear()
            self._layer_tile_cache.clear()
            self._forecast_cache.clear()
            self._improving_cache.clear()

    @staticmethod
    def _encode_png(arr: np.ndarray, mode: str) -> bytes:
        buf = io.BytesIO()
        Image.fromarray(arr, mode=mode).save(buf, format="PNG", compress_level=1)
        return buf.getvalue()

    def _findings_here(self, species: str) -> List[Dict[str, Any]]:
        """Active findings that fall inside this comarca."""
        return [r for r in active_findings(species, self.findings_store) if self.cell_at(r["lon"], r["lat"]) is not None]

    def cell_at(self, lon: float, lat: float) -> Optional[Tuple[int, int]]:
        """Row and column of a point, or None outside this comarca."""
        x, y = wgs84_to_utm30n(lon, lat)
        r, c = (int(np.rint(v)) for v in self.grid.xy_to_rowcol(float(x), float(y)))
        return (r, c) if 0 <= r < self.grid.height and 0 <= c < self.grid.width else None

    def _apply_findings_update(
        self,
        records: List[Dict[str, Any]],
        target_date: str,
        static_hab: np.ndarray,
        dyn_fruiting: np.ndarray,
        guild: str = "ectomycorrhizal_mixed",
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Apply two-level Bayesian update from recorded user GPS findings.

        1) Perennial local mycelium memory (180 m Gaussian around confirmed findings).
        2) Active-bloom niche signal (last 12 days): reinforces ecologically twin slopes
           (same host tree or open-habitat class, similar elevation & orientation) or gently dampens on absences.
        """
        base_final = np.clip(static_hab * dyn_fruiting, 0.0, 1.0).astype(np.float32)
        x_grid, y_grid = self.grid.meshgrid_xy()
        dem = self.static["dem"].astype(np.float64)
        northness = self.static["northness"].astype(np.float64)
        is_grassland = guild == "grassland_eryngium"
        if is_grassland:
            open_hab_arr = (
                np.rint(self.static["open_habitat_id"]).astype(np.int16)
                if "open_habitat_id" in self.static
                else None
            )
            host_id = open_hab_arr
        else:
            open_hab_arr = None
            host_id = np.rint(self.static["host_id"]).astype(np.int16)
        t_cur = date.fromisoformat(target_date)

        local_mycelium = np.zeros_like(dem, dtype=np.float64)
        niche_pos = np.zeros_like(dem, dtype=np.float64)
        niche_neg = np.zeros_like(dem, dtype=np.float64)
        reach = int(np.ceil(5.0 * 180.0 / self.grid.resolution_m))  # beyond 5 sigma the 180 m kernel is nothing

        for rec in records:
            ux, uy = wgs84_to_utm30n(rec["lon"], rec["lat"])
            rf, cf = self.grid.xy_to_rowcol(float(ux), float(uy))
            ri, ci = int(np.rint(rf)), int(np.rint(cf))
            near = np.s_[max(0, ri - reach):ri + reach + 1, max(0, ci - reach):ci + reach + 1]
            dist2 = (x_grid[near] - float(ux)) ** 2 + (y_grid[near] - float(uy)) ** 2
            local_k = np.exp(-dist2 / (2.0 * (180.0 ** 2)))

            if rec["found"]:
                local_mycelium[near] = np.maximum(local_mycelium[near], local_k)

            # Temporal proximity check (0..12 days before target_date)
            try:
                d_rec = date.fromisoformat(rec["date"][:10])
                age_days = (t_cur - d_rec).days
            except ValueError:
                age_days = 999

            if 0 <= age_days <= 12:
                w_time = float(np.exp(-age_days / 7.0))
                rec_elev = float(dem[ri, ci])
                rec_north = float(northness[ri, ci])

                if host_id is not None:
                    rec_host = int(host_id[ri, ci])
                    same_host = (host_id == rec_host) & (rec_host > 0)
                else:
                    same_host = np.zeros_like(dem, dtype=bool)
                elev_sim = np.exp(-((dem - rec_elev) ** 2) / (2.0 * (140.0 ** 2)))
                asp_sim = np.exp(-((northness - rec_north) ** 2) / (2.0 * (0.55 ** 2)))
                niche_k = np.where(same_host, w_time * elev_sim * asp_sim, 0.0)
                # Blend strong local signal with niche similarity
                signal = 0.65 * niche_k
                signal[near] = np.maximum(signal[near], w_time * local_k)
                if rec["found"]:
                    niche_pos = np.maximum(niche_pos, signal)
                else:
                    niche_neg = np.maximum(niche_neg, signal)

        st_adj = static_hab.astype(np.float64) + (1.0 - static_hab.astype(np.float64)) * (0.45 * local_mycelium)
        # A finding can correct the habitat map, but never revives a burnt forest or turns urban/water into pasture
        fire_ok = (self.static["fire_year"] == 0) if "fire_year" in self.static else True
        if is_grassland:
            grass_ok = (open_hab_arr > 0) if open_hab_arr is not None else False
            unmapped = (local_mycelium > 0.3) & fire_ok & grass_ok
        else:
            unmapped = (local_mycelium > 0.3) & fire_ok
        st_adj = np.where(static_hab > 0.01, np.clip(st_adj, 0.0, 1.0), np.where(unmapped, 0.35 * local_mycelium, 0.0))

        dyn_adj = dyn_fruiting.astype(np.float64)
        # Positive Bayesian uplift on confirmed active bloom niche; gentle dampening on recent absences
        dyn_adj = dyn_adj + (1.0 - dyn_adj) * (0.28 * niche_pos)
        dyn_adj = dyn_adj * (1.0 - 0.14 * niche_neg)
        dyn_adj = np.clip(dyn_adj, 0.0, 1.0)

        final_adj = np.clip(st_adj * dyn_adj, 0.0, 1.0)
        delta_pct = (final_adj - base_final) * 100.0
        return (
            st_adj.astype(np.float32),
            dyn_adj.astype(np.float32),
            final_adj.astype(np.float32),
            delta_pct.astype(np.float32),
        )

    def get_weather(
        self,
        target_date: str,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        forecast_days: int = 0,
    ) -> DailyWeatherSeries:
        target_iso = target_date[:10]
        fc_n = max(int(forecast_days), 0)
        edition = live_edition() if use_live_weather else scenario
        key = f"{edition}:{target_iso}:+{fc_n}"

        def _try_cache_or_slice() -> Optional[DailyWeatherSeries]:
            with self._cache_lock:
                hit = self._weather_cache.get(key)
                if hit is not None:
                    return hit
                if use_live_weather and fc_n < 10:
                    wider = self._weather_cache.get(f"{edition}:{target_iso}:+10")
                    if wider is not None:
                        end_iso_local = (date.fromisoformat(target_iso) + timedelta(days=fc_n)).isoformat()
                        if end_iso_local in wider.dates:
                            end_idx = wider.dates.index(end_iso_local)
                            sliced = self._slice_weather_window(wider, end_idx, lookback_days=28 + fc_n)
                            self._weather_cache[key] = sliced
                            return sliced
            return None

        cached_hit = _try_cache_or_slice()
        if cached_hit is not None:
            return cached_hit

        if use_live_weather and date.fromisoformat(target_iso) > date.today() + timedelta(days=15):
            # Beyond the 15-day live forecast horizon: degrade directly to 10-year historical
            # climatology without calling Open-Meteo or serving a wrong-season live cache.
            use_live_weather = False
            scenario = "climatology"

        if use_live_weather:
            # Serialize live weather fetches per zone engine so concurrent mobile requests
            # (/api/inspect, /api/summary, /api/forecast, /api/improving_sectors) share ONE
            # upstream fetch instead of firing a 4x Open-Meteo + 5-station AEMET storm.
            with self._weather_fetch_lock:
                cached_hit = _try_cache_or_slice()
                if cached_hit is not None:
                    return cached_hit
                with self._cache_lock:  # previous editions are never read again
                    for old in [k for k in self._weather_cache if k.startswith("live") and not k.startswith(f"{edition}:")]:
                        del self._weather_cache[old]

                lat_c = 0.5 * (self.cfg.bbox_wgs84.min_lat + self.cfg.bbox_wgs84.max_lat)
                lon_c = 0.5 * (self.cfg.bbox_wgs84.min_lon + self.cfg.bbox_wgs84.max_lon)
                zone_id = getattr(self.cfg, "zone_id", "guadarrama_lozoya")
                target_dt = date.fromisoformat(target_iso)
                start_dt = target_dt - timedelta(days=28)
                end_dt = target_dt + timedelta(days=fc_n)
                today_dt = date.today()
                today_iso = today_dt.isoformat()
                start_iso = start_dt.isoformat()
                end_iso = end_dt.isoformat()

                store = _ReadableStore(self._weather_store)

                # 1) Pure past window: serve directly from the persistent store with zero API calls
                if end_dt < today_dt:
                    stored_obs = store.load_series(zone_id, start_iso, end_iso, require_all_observed=True) or store.load_series(
                        zone_id, start_iso, end_iso
                    )
                    if stored_obs is not None:
                        with self._cache_lock:
                            self._weather_cache[key] = stored_obs
                        return stored_obs

                # 1b) Fresh today-synced live window in the store: avoid repeating slow AEMET/Open-Meteo
                #     network calls when today's weather & forecast are already stored up to date.
                yest_iso = (today_dt - timedelta(days=1)).isoformat()
                past_is_stored = start_dt >= today_dt or store.get_missing_observed_span(zone_id, start_iso, yest_iso) is None
                if end_dt >= today_dt and past_is_stored:
                    today_rec = store.load_rows(zone_id, today_iso, today_iso).get(today_iso)
                    if today_rec and _local_day(today_rec.get("updated_at")) == today_iso:
                        fetch_end_iso = (
                            (target_dt + timedelta(days=max(fc_n, 10))).isoformat() if target_dt == today_dt else end_iso
                        )
                        stored_today = store.load_series(zone_id, start_iso, fetch_end_iso)
                        if stored_today is None and fetch_end_iso != end_iso:
                            stored_today = store.load_series(zone_id, start_iso, end_iso)
                        if stored_today is not None:
                            # Today's synced live weather + forecast is fresh (updated today), so mark it as live
                            # rather than offline cache while preserving `aemet+` and `+aifs` markers.
                            stored_today.source = (
                                stored_today.source
                                .replace("weather-store-cached", "open-meteo-live")
                                .replace("weather-store-observed", "open-meteo-live")
                            )
                            with self._cache_lock:
                                if target_dt == today_dt and fetch_end_iso in stored_today.dates:
                                    self._weather_cache[f"{edition}:{target_iso}:+{max(fc_n, 10)}"] = stored_today
                                if end_iso in stored_today.dates and stored_today.dates[-1] != end_iso:
                                    end_idx = stored_today.dates.index(end_iso)
                                    stored_today = self._slice_weather_window(stored_today, end_idx, lookback_days=28 + fc_n)
                                self._weather_cache[key] = stored_today
                            return stored_today

                try:
                    if OPEN_METEO_PAUSE.active(zone_id):
                        raise ConnectionError("Open-Meteo did not answer a moment ago")
                    # 2) Incremental live fetch: if all past observed days (< today) are already stored, only ask
                    #    Open-Meteo for the days since three days ago + fresh forward forecast and merge.
                    stored_past: Optional[DailyWeatherSeries] = None
                    req_lookback = 28
                    if start_dt < today_dt and past_is_stored:
                        stored_past = store.load_series(zone_id, start_iso, yest_iso, require_all_observed=True)
                        if stored_past is not None:
                            req_lookback = max(3, (target_dt - today_dt).days + 3)

                    fetch_fc_n = max(fc_n, 10) if target_dt == today_dt else fc_n
                    try:
                        series = fetch_open_meteo_series(
                            lat_c, lon_c, target_iso, lookback_days=req_lookback, forecast_days=fetch_fc_n
                        )
                    except Exception:
                        OPEN_METEO_PAUSE.failed(zone_id)
                        raise
                    if stored_past is not None:
                        series = WeatherHistoryStore.merge_series(stored_past, series, source_label=series.source)

                    # 1) Anchor past days to official AEMET station measurements: those already stored and, if the
                    #    last days have none, the ones AEMET gives now (it never supplies today's daily summary).
                    ref_station = getattr(self.cfg, "ref_station", None)
                    if not ref_station:
                        stations = self.cfg.data_sources.get("aemet_stations", [])
                        ref_station = next((s for s in stations if s.get("idema") == "3104Y"), stations[0] if stations else None)
                    if ref_station:
                        lately_measured = stored_past is not None and bool(np.any(stored_past.station_share[-10:] > 0))
                        aemet_obs: Dict[str, Dict[str, float]] = {}
                        if not lately_measured and AEMETClient().is_configured and not AEMET_PAUSE.active(zone_id):
                            fast = partial(fetch_aemet_daily_summary, timeout=_AEMET_LIVE_TIMEOUT_SECS, max_attempts=1)
                            try:
                                if getattr(self.cfg, "stations", None):
                                    aemet_obs = fetch_zone_station_days(self.cfg, target_iso, fetch=fast, max_workers=3)
                                else:
                                    aemet_obs = dict(fast(ref_station["idema"], target_iso))
                            except Exception:
                                pass
                            if not aemet_obs:
                                AEMET_PAUSE.failed(zone_id)
                        ref_elev = float(ref_station.get("elev_m", 1159.0))
                        series = fuse_aemet_with_open_meteo(
                            series,
                            store.with_measured_days(zone_id, aemet_obs, series.dates[0], yest_iso, ref_elev) or aemet_obs,
                            station_elev_m=ref_elev,
                        )

                    # 2) Apply validated out-of-sample orographic rain (Foehn) & valley T_min calibration
                    #    on forecast days (today included: AEMET never supplies it as an observed day).
                    series = apply_orographic_forecast_calibration(
                        series, zone_id=zone_id, today_iso=today_iso
                    )

                    # Persist observed days permanently & log today's forecast snapshot
                    try:
                        self._weather_store.upsert_series(zone_id, series)
                    except Exception:
                        pass

                    with self._cache_lock:
                        self._weather_cache[f"{edition}:{target_iso}:+{fetch_fc_n}"] = series
                        if fetch_fc_n != fc_n and end_iso in series.dates:
                            end_idx = series.dates.index(end_iso)
                            sliced = self._slice_weather_window(series, end_idx, lookback_days=28 + fc_n)
                            self._weather_cache[key] = sliced
                            return sliced
                        self._weather_cache[key] = series
                    return series
                except Exception:
                    # 3) Graceful offline degradation: reuse persisted real weather & last forecast snapshot
                    #    before ever falling back to generic monthly climatology.
                    stored_full = store.load_series(zone_id, start_iso, end_iso)
                    if stored_full is not None:
                        with self._cache_lock:
                            self._weather_cache[key] = stored_full
                        return stored_full

                    ref_station = getattr(self.cfg, "ref_station", None)
                    if not ref_station:
                        stations = self.cfg.data_sources.get("aemet_stations", [])
                        ref_station = next((s for s in stations if s.get("idema") == "3104Y"), stations[0] if stations else {})
                    clim_fallback = build_monthly_climatology_series(
                        month=target_dt.month,
                        target_date=target_iso,
                        station_idema=ref_station.get("idema") if isinstance(ref_station, dict) else None,
                        ref_elevation_m=float((ref_station or {}).get("elev_m", 1350.0)),
                        forecast_days=fc_n,
                    )
                    stitched = store.load_stitched_with_fallback(
                        zone_id, clim_fallback, min_stored_days=7
                    )
                    if stitched is not None:
                        with self._cache_lock:
                            self._weather_cache[key] = stitched
                        return stitched

                    # Never fall back from live weather to a synthetic optimal scenario (e.g. autumn_bloom);
                    # degrade gracefully to historical monthly climatology for the requested month.
                    scenario = "climatology"

        if scenario in ("climatology", "climatology_2y", "climatology_5y", "climatology_10y"):
            win_yrs = 10
            if scenario == "climatology_2y":
                win_yrs = 2
            elif scenario == "climatology_5y":
                win_yrs = 5
            elif scenario == "climatology_10y":
                win_yrs = 10

            series = self._build_historical_window_series(
                target_iso=target_iso,
                window_years=win_yrs,
                forecast_days=fc_n,
            )
            if series is None:
                ref_station = getattr(self.cfg, "ref_station", None)
                if not ref_station:
                    stations = self.cfg.data_sources.get("aemet_stations", [])
                    ref_station = next((s for s in stations if s.get("idema") == "3104Y"), stations[0] if stations else {})
                m = date.fromisoformat(target_iso).month
                series = build_monthly_climatology_series(
                    month=m,
                    target_date=target_iso,
                    station_idema=ref_station.get("idema") if isinstance(ref_station, dict) else None,
                    ref_elevation_m=float((ref_station or {}).get("elev_m", 1350.0)),
                    forecast_days=fc_n,
                )
            with self._cache_lock:
                self._weather_cache[key] = series
            return series

        series = build_scenario_series(scenario=scenario, target_date=target_iso, forecast_days=fc_n)
        with self._cache_lock:
            self._weather_cache[key] = series
        return series

    @staticmethod
    def _slice_weather_window(
        full_series: DailyWeatherSeries,
        end_idx: int,
        lookback_days: int = 28,
    ) -> DailyWeatherSeries:
        end_i = min(max(int(end_idx), 0), len(full_series.dates) - 1)
        start_i = max(0, end_i - lookback_days)
        sliced_tmin = (
            full_series.temp_min_c[start_i : end_i + 1]
            if full_series.temp_min_c is not None
            else None
        )
        sliced_wdir = (
            full_series.wind_dir_deg[start_i : end_i + 1]
            if full_series.wind_dir_deg is not None
            else None
        )
        before = full_series.precip_mm[:start_i]
        if full_series.prior_precip_mm is not None:
            before = np.concatenate([full_series.prior_precip_mm, before])
        return DailyWeatherSeries(
            dates=full_series.dates[start_i : end_i + 1],
            precip_mm=full_series.precip_mm[start_i : end_i + 1],
            temp_2m_c=full_series.temp_2m_c[start_i : end_i + 1],
            soil_temp_c=full_series.soil_temp_c[start_i : end_i + 1],
            soil_moisture=full_series.soil_moisture[start_i : end_i + 1],
            wind_kmh=full_series.wind_kmh[start_i : end_i + 1],
            et0_mm=full_series.et0_mm[start_i : end_i + 1],
            ref_elevation_m=full_series.ref_elevation_m,
            source=full_series.source,
            temp_min_c=sliced_tmin,
            wind_dir_deg=sliced_wdir,
            prior_precip_mm=before[-PRIOR_RAIN_DAYS:] if len(before) else None,
            station_share=None if full_series.station_share is None else full_series.station_share[start_i : end_i + 1],
        )

    def _with_prior_rain(self, series: DailyWeatherSeries) -> DailyWeatherSeries:
        """Add the stored rain of the days before the window. Species with a short memory never need it."""
        have = 0 if series.prior_precip_mm is None else len(series.prior_precip_mm)
        missing = PRIOR_RAIN_DAYS - have
        if missing <= 0:
            return series
        end = date.fromisoformat(series.dates[0]) - timedelta(days=have + 1)
        days = [(end - timedelta(days=i)).isoformat() for i in range(missing - 1, -1, -1)]
        try:
            rows = self._weather_store.load_rows(getattr(self.cfg, "zone_id", "guadarrama_lozoya"), days[0], days[-1])
        except Exception:
            return series
        rain = [(rows.get(d) or {}).get("precip_mm") for d in days]
        if any(r is None for r in rain):
            return series
        older = np.array(rain, dtype=np.float64)
        return replace(series, prior_precip_mm=older if have == 0 else np.concatenate([older, series.prior_precip_mm]))

    @staticmethod
    def _resolve_effective_base_date(
        target_date: str,
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
    ) -> Optional[str]:
        """Return the forecast anchor date when target_date belongs to a forward forecast window.

        - If `base_date` is provided and `0 <= (target_date - base_date) <= 14`, anchor to `base_date`.
        - Otherwise, if `use_live_weather=True` and `0 <= (target_date - today) <= 14`, automatically
          anchor to `today` so single-day queries and the +10d forecast curve always slice the exact
          same unified live series (Open-Meteo + AEMET 7d forecast).
        """
        target_iso = target_date[:10]
        try:
            t_dt = date.fromisoformat(target_iso)
        except ValueError:
            return None

        if base_date:
            base_iso = base_date[:10]
            try:
                b_dt = date.fromisoformat(base_iso)
            except ValueError:
                b_dt = None
            if b_dt is not None:
                off = (t_dt - b_dt).days
                if 0 <= off <= 14:
                    return base_iso

        if use_live_weather:
            today_dt = date.today()
            off = (t_dt - today_dt).days
            if 0 <= off <= 14:
                return today_dt.isoformat()

        return None

    def _get_weather_for_date(
        self,
        target_date: str,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
    ) -> DailyWeatherSeries:
        """Fetch the 29-day weather window ending on target_date, sliced from base_date's forecast when anchored."""
        target_iso = target_date[:10]
        effective_base = self._resolve_effective_base_date(
            target_iso,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )
        if effective_base is None:
            return self.get_weather(target_iso, scenario=scenario, use_live_weather=use_live_weather, forecast_days=0)

        offset = (date.fromisoformat(target_iso) - date.fromisoformat(effective_base)).days
        fc_days = max(10, offset)
        full_series = self.get_weather(
            effective_base,
            scenario=scenario,
            use_live_weather=use_live_weather,
            forecast_days=fc_days,
        )
        if target_iso in full_series.dates:
            end_idx = full_series.dates.index(target_iso)
        elif effective_base in full_series.dates:
            end_idx = min(full_series.dates.index(effective_base) + offset, len(full_series.dates) - 1)
        else:
            base_idx = max(0, len(full_series.dates) - 1 - fc_days)
            end_idx = min(base_idx + offset, len(full_series.dates) - 1)
        return self._slice_weather_window(full_series, end_idx)

    def _get_static_habitat(self, species: str, solar_key: str) -> Dict[str, np.ndarray]:
        return self._static_cache.get_or_make(
            (species, solar_key),
            lambda: compute_static_habitat(
                self.static, self.profiles[species], season_solar_key=solar_key,
                elevation_shift_m=float(getattr(self.cfg, "elevation_shift_m", 0.0) or 0.0)),
        )

    def _terrain(self, solar_key: str, ref_elevation_m: float) -> Dict[str, np.ndarray]:
        return self._weather_maps.get_or_make(
            ("terrain", solar_key, float(ref_elevation_m)),
            lambda: terrain_terms(self.static, ref_elevation_m, solar_key),
        )

    def _microclimate(self, weather: DailyWeatherSeries, solar_key: str, profile: Dict[str, Any]) -> Dict[str, np.ndarray]:
        """Maps of one day of weather. Those that do not depend on the species are computed and kept once for all."""
        day, signals = (solar_key, _weather_key(weather)), species_signals(profile)

        def terrain() -> Dict[str, np.ndarray]:
            return self._terrain(solar_key, weather.ref_elevation_m)

        return {
            **self._weather_maps.get_or_make(("day", *day), lambda: weather_maps(terrain(), weather)),
            **self._weather_maps.get_or_make(("shock", *day, signals), lambda: shock_maps(terrain(), weather, signals)),
            **(rule_maps(terrain(), weather, profile) if profile.get("fruiting_rule") else {}),
        }

    def build_circle_mask(
        self,
        center_lon: float,
        center_lat: float,
        radius_km: float,
    ) -> np.ndarray:
        """Boolean raster mask covering pixels inside a circular area (center_lon, center_lat, radius_km)."""
        cx, cy = wgs84_to_utm30n(float(center_lon), float(center_lat))
        xx, yy = self.grid.meshgrid_xy()
        dist_sq = (xx - float(cx)) ** 2 + (yy - float(cy)) ** 2
        radius_m = max(150.0, float(radius_km) * 1000.0)
        return dist_sq <= (radius_m ** 2)

    def _area_mask(self, custom_circle: Optional[Tuple[float, float, float]]) -> Optional[np.ndarray]:
        """Cells inside the user's own zone, or None when the whole comarca is asked for."""
        if custom_circle is None:
            return None
        mask = self.build_circle_mask(*custom_circle)
        if not np.any(mask):
            raise OutOfCoverage()
        return mask

    @staticmethod
    def _circle_key(custom_circle: Optional[Tuple[float, float, float]]) -> Optional[Tuple[float, float, float]]:
        if not custom_circle:
            return None
        return (
            round(float(custom_circle[0]), 4),
            round(float(custom_circle[1]), 4),
            round(float(custom_circle[2]), 2),
        )

    def forecast_evolution(
        self,
        species: str = "edulis",
        base_date: str = "2026-10-18",
        days: int = 10,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        lon: Optional[float] = None,
        lat: Optional[float] = None,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        """Project day-by-day Boletus suitability evolution over the next `days` (default 10)."""
        if species not in self.profiles:
            raise ValueError(f"Unknown species '{species}'.")

        days = max(1, min(int(days), 14))
        base_iso = base_date[:10]
        ckey = self._circle_key(custom_circle)
        fc_key = (
            species,
            base_iso,
            days,
            self._live_mode() if use_live_weather else scenario,
            round(float(lon), 5) if lon is not None else None,
            round(float(lat), 5) if lat is not None else None,
            ckey,
            findings_key(self._findings_here(species)),
        )
        with self._cache_lock:
            if fc_key in self._forecast_cache:
                self._forecast_cache.move_to_end(fc_key)
                return self._forecast_cache[fc_key]

        fc_days = max(10, days)
        full_series = self.get_weather(base_iso, scenario=scenario, use_live_weather=use_live_weather, forecast_days=fc_days)
        profile = self.profiles[species]
        legal = self.legal_grid(base_iso, weekly=False)
        pixel_ha = (self.grid.resolution_m ** 2) / 10000.0
        area_mask = self._area_mask(custom_circle)

        # Locate optional inspected point
        pt_rc = None
        point_prohibited = False
        if lon is not None and lat is not None:
            pt_rc = self.cell_at(lon, lat)
            point_prohibited = pt_rc is not None and bool(int(legal[pt_rc]) == 0)

        timeline: List[Dict[str, Any]] = []
        soils: List[Tuple[float, float]] = []  # of the place asked about and of the whole comarca
        every_day = self._evaluate_days(species, full_series, base_iso, days, scenario, use_live_weather)
        for offset, (d_str, precip_day, res) in enumerate(every_day):
            suit = res["final_suitability"]
            legal = self.legal_grid(d_str, weekly=False)  # the curve keeps its value on a closed day, marked as such
            legal_ok = ((legal != 0) & area_mask) if area_mask is not None else (legal != 0)
            if area_mask is not None:
                opt_ha = float(np.sum((suit >= 0.55) & legal_ok)) * pixel_ha
                mean_suit = float(np.mean(suit[area_mask]))
                max_suit = float(np.max(suit[legal_ok])) if np.any(legal_ok) else 0.0
                mean_st = float(np.mean(res["soil_temp_c"][area_mask]))
                mean_sm = float(np.mean(res["soil_moisture"][area_mask]))
            else:
                opt_ha = float(np.sum((suit >= 0.55) & legal_ok)) * pixel_ha
                mean_suit = float(np.mean(suit))
                max_suit = float(np.max(suit[legal_ok])) if np.any(legal_ok) else 0.0
                mean_st = float(np.mean(res["soil_temp_c"]))
                mean_sm = float(np.mean(res["soil_moisture"]))

            item: Dict[str, Any] = {
                "day_offset": offset,
                "date": d_str,
                "precip_mm": round(precip_day, 1),
                "soil_temp_c": round(mean_st, 1),
                "soil_moisture": round(mean_sm, 3),
                "mean_suitability_pct": round(mean_suit * 100.0, 1),
                "max_suitability_pct": round(max_suit * 100.0, 1),
                "optimal_harvestable_ha": round(opt_ha, 1),
            }
            if self._weekday_refs():
                item["closed"] = self.closed_day(d_str) is not None
            if pt_rc is not None and not point_prohibited:
                # A day outside the autumn-only season counts as 0: the point cannot be picked then
                day_ok = legal[pt_rc[0], pt_rc[1]] != 0
                item["point_suitability_pct"] = round(float(suit[pt_rc[0], pt_rc[1]]) * 100.0, 1) if day_ok else 0.0
                tmin_day = float(res["air_temp_min_c"][pt_rc[0], pt_rc[1]])
                vinv_day = float(res["valley_inversion_c"][pt_rc[0], pt_rc[1]])
            else:
                tmin_arr = res["air_temp_min_c"][area_mask] if area_mask is not None else res["air_temp_min_c"]
                vinv_arr = res["valley_inversion_c"][area_mask] if area_mask is not None else res["valley_inversion_c"]
                # 15th percentile captures cold valley bottoms & upper slopes at risk of frost
                tmin_day = float(np.percentile(tmin_arr, 15))
                vinv_day = float(np.percentile(vinv_arr, 15))
            frost_day = _classify_frost_risk(tmin_day, vinv_day)
            zone_soil = float(np.mean(res["soil_temp_c"]))
            soils.append((float(res["soil_temp_c"][pt_rc]) if pt_rc is not None else mean_st, zone_soil))
            item["temp_min_c"] = frost_day["temp_min_c"]
            item["frost_risk_level"] = frost_day["level"]
            item["frost_alert"] = frost_day["level"] == "alto"
            timeline.append(item)

        confidence_summary: Dict[str, Any] = {"has_ai_spread": False}
        if use_live_weather and is_forecast_source(full_series.source):
            confidence_summary = self._add_confidence(timeline, soils, species)

        prim_key = "point_suitability_pct" if (pt_rc is not None and not point_prohibited) else "max_suitability_pct"
        delta = timeline[-1][prim_key] - timeline[0][prim_key] if len(timeline) >= 2 else 0.0
        if delta >= 3.0:
            trend = f"En ascenso (+{delta:.1f} pts en {len(timeline) - 1} días)"
        elif delta <= -3.0:
            trend = f"En descenso ({delta:.1f} pts en {len(timeline) - 1} días)"
        else:
            trend = f"Estable ({delta:+.1f} pts)"

        open_days = [x for x in timeline if not x.get("closed")]
        peak = max(open_days or timeline, key=lambda x: x[prim_key]) if timeline else None
        out = {
            "zone_name": self.cfg.name,
            "species": species,
            "species_name": profile["scientific_name"],
            "base_date": base_iso,
            "weather_source": full_series.source,
            "weather_source_label": _public_weather_source_label(full_series.source),
            "weather_mode": _classify_weather_mode(full_series.source),
            "point_prohibited": point_prohibited,
            "aemet_active": full_series.source.startswith("aemet+"),
            "trend_label": trend,
            "peak_day": peak,
            "confidence_summary": confidence_summary,
            "days": timeline,
        }
        if self._weekday_refs():
            out["closed_day"] = self.closed_day(base_iso)
        if not use_live_weather or fc_key[3] == self._live_mode():
            with self._cache_lock:
                self._forecast_cache[fc_key] = out
                if len(self._forecast_cache) > 128:
                    self._forecast_cache.popitem(last=False)
        return out

    def _add_confidence(self, timeline: List[Dict[str, Any]], soils: List[Tuple[float, float]], species: str) -> Dict[str, Any]:
        """Write in each day of the curve how sure its weather is, and return the summary. The calendar copies it from here.

        It comes from comparing two weather models, if this machine has a recent comparison (two days at most), and if not
        from what the morning sync stored for the whole comarca.
        """
        bb, today = self.cfg.bbox_wgs84, date.today()
        centre = dict(lat=0.5 * (bb.min_lat + bb.max_lat), lon=0.5 * (bb.min_lon + bb.max_lon))
        dates = [it["date"] for it in timeline]
        models: Dict[str, Dict[str, Any]] = {}
        stored: Dict[str, Dict[str, Any]] = {}
        if self._weather_store.is_divergence_cache_fresh(**centre, today=today, max_age_days=2):
            models = load_ai_ensemble_divergence(**centre, dates=dates, today=today)
        if not models:
            try:
                zone_id = str(getattr(self.cfg, "zone_id", None) or "guadarrama_lozoya")
                stored = self._weather_store.load_today_calendar_confidence(zone_id, species, today.isoformat(), dates)
            except Exception:
                stored = {}
        later: List[Tuple[float, str]] = []
        for it, (soil, zone_soil) in zip(timeline, soils):
            known = models.get(it["date"]) or stored.get(it["date"])
            if not known:
                continue
            level = str(known["confidence_level"])
            spread = float(known["spread_pct"] if models else known["uncertainty_pct"])
            prim = float(it.get("point_suitability_pct", it["max_suitability_pct"]))
            near_limit = partial(
                _thermal_cliff_uncertainty, temp_min_c=float(it["temp_min_c"]), species=species, day_offset=int(it["day_offset"]))
            label = _CONFIDENCE_LABELS.get(level, level.capitalize())
            # What was stored already counts a soil near its limit when the average of the comarca is there
            if not stored or near_limit(0.0, level, label, round(zone_soil, 1))[0] == 0.0:
                spread, level, label = near_limit(spread, level, label, round(soil, 1), primary_pct=prim)
            elif prim < 1.5:
                spread = min(spread, 2.5)
            it["uncertainty_pct"] = round(spread, 1)
            it["band_low_pct"] = round(max(0.0, prim - spread), 1)
            it["band_high_pct"] = round(min(100.0, prim + spread), 1)
            it["confidence_level"] = level
            it["confidence_label"] = label
            if int(it["day_offset"]) >= 5:
                later.append((spread, level))
        if not later:
            return {"has_ai_spread": False}
        levels = [level for _, level in later]
        far = [m for d, m in models.items() if d in dates[5:]]
        gap_t, gap_p = (float(np.mean([m[k] for m in far])) if far else 0.0 for k in ("delta_temp_c", "delta_precip_mm"))
        if levels.count("baja") >= 2 or gap_t >= 2.2 or gap_p >= 5.0:
            overall = "baja"
        elif levels.count("alta") >= max(1, len(levels) - 1) and gap_t <= 1.0 and gap_p <= 2.0:
            overall = "alta"
        else:
            overall = "media"
        return {
            "has_ai_spread": True,
            "level": overall,
            "label": _CONFIDENCE_LABELS[overall],
            "avg_uncertainty_pct": round(float(np.mean([spread for spread, _ in later])), 1),
        }

    def _get_wgs84_bbox_mask(self, margin_deg: float = 0.0006) -> np.ndarray:
        """Boolean grid mask of pixels strictly inside cfg.bbox_wgs84 (excludes tilted UTM corner overhang)."""
        mask = getattr(self, "_wgs84_bbox_mask_cache", None)
        if mask is not None:
            return mask
        rows = np.arange(self.grid.height, dtype=np.float64)
        cols = np.arange(self.grid.width, dtype=np.float64)
        rr, cc = np.meshgrid(rows, cols, indexing="ij")
        xx, yy = self.grid.rowcol_to_xy(rr, cc)
        lon_g, lat_g = utm30n_to_wgs84(xx, yy)
        bb = self.cfg.bbox_wgs84
        mask = (
            (lon_g >= bb.min_lon + margin_deg)
            & (lon_g <= bb.max_lon - margin_deg)
            & (lat_g >= bb.min_lat + margin_deg)
            & (lat_g <= bb.max_lat - margin_deg)
        )
        self._wgs84_bbox_mask_cache = mask
        return mask

    def find_improving_sectors(
        self,
        species: str = "edulis",
        base_date: str = "2026-10-18",
        days: int = 10,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        top_n: int = 5,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        """Identify harvestable 500m sectors with strongest positive improvement over the next `days`."""
        days = max(1, min(int(days), 14))
        base_iso = base_date[:10]
        ckey = self._circle_key(custom_circle)
        imp_key = (species, base_iso, days, self._live_mode() if use_live_weather else scenario, top_n, ckey,
                   findings_key(self._findings_here(species)))
        with self._cache_lock:
            if imp_key in self._improving_cache:
                self._improving_cache.move_to_end(imp_key)
                return self._improving_cache[imp_key]

        full_series = self.get_weather(base_iso, scenario=scenario, use_live_weather=use_live_weather, forecast_days=max(10, days))
        # Pickable on both ends of the horizon (some areas are autumn-only)
        legal = np.minimum(
            self.legal_grid(base_iso, weekly=False),
            self.legal_grid((date.fromisoformat(base_iso) + timedelta(days=days)).isoformat(), weekly=False),
        )
        area_mask = self._area_mask(custom_circle)

        # Every day of the curve, so that the best day announced is the best one the curve shows
        every_day = self._evaluate_days(species, full_series, base_iso, days, scenario, use_live_weather)
        grids = [(d_str, res["final_suitability"]) for d_str, _, res in every_day]
        allowed = {d_str: self.closed_day(d_str) is None for d_str, _ in grids}  # never announce a day when it is forbidden
        allowed_suits = [suit for d_str, suit in grids if allowed[d_str]]
        peak_suit = np.max(np.stack(allowed_suits if allowed_suits else [grids[0][1]]), axis=0)
        today_suit = grids[0][1]
        step = max(1, int(round(600.0 / self.grid.resolution_m)))
        # Prefer interior legal pixels (>=1 cell away from prohibited boundaries) and strictly inside WGS84 zone bbox
        bbox_mask = self._get_wgs84_bbox_mask()
        bb = self.cfg.bbox_wgs84
        legal_mask_full = (legal != 0) & bbox_mask
        if area_mask is not None:
            legal_mask_full = legal_mask_full & area_mask
        safe_interior_full = binary_erosion(legal_mask_full, structure=np.ones((3, 3), dtype=bool), border_value=1)

        candidates: List[Dict[str, Any]] = []
        for r0 in range(0, self.grid.height, step):
            r1 = min(self.grid.height, r0 + step)
            for c0 in range(0, self.grid.width, step):
                c1 = min(self.grid.width, c0 + step)
                blk_l = legal[r0:r1, c0:c1]
                valid = (blk_l != 0) & bbox_mask[r0:r1, c0:c1]
                if area_mask is not None:
                    valid = valid & area_mask[r0:r1, c0:c1]
                if not np.any(valid):
                    continue
                blk_safe = safe_interior_full[r0:r1, c0:c1] & valid
                pick_mask = blk_safe if np.any(blk_safe) else valid

                blk_t0 = today_suit[r0:r1, c0:c1]
                blk_peak = peak_suit[r0:r1, c0:c1]
                blk_delta = blk_peak - blk_t0

                # Anchor strictly on the best legal pixel inside this block (consistent with get_summary & inspect_point)
                score_blk = np.where(pick_mask, blk_delta + 0.35 * blk_peak, -1e9)
                flat_best = int(np.argmax(score_blk))
                dr, dc = divmod(flat_best, blk_l.shape[1])
                rc = r0 + dr
                cc = c0 + dc
                if legal[rc, cc] == 0:
                    continue

                ux, uy = self.grid.rowcol_to_xy(np.array([rc]), np.array([cc]))
                lon, lat = utm30n_to_wgs84(ux[0], uy[0])
                lon_r = round(float(lon), 5)
                lat_r = round(float(lat), 5)
                if not (bb.min_lon <= lon_r <= bb.max_lon and bb.min_lat <= lat_r <= bb.max_lat):
                    continue
                ux_r, uy_r = wgs84_to_utm30n(lon_r, lat_r)
                rf_r, cf_r = self.grid.xy_to_rowcol(float(ux_r), float(uy_r))
                ri_r = int(np.clip(np.rint(rf_r), 0, self.grid.height - 1))
                ci_r = int(np.clip(np.rint(cf_r), 0, self.grid.width - 1))
                if legal[ri_r, ci_r] == 0:
                    ri_r, ci_r = rc, cc

                # Report exact pixel suitability across the +10d horizon so button percentages match Inspector & Forecast 1:1
                pt_t0_pct = float(today_suit[ri_r, ci_r]) * 100.0
                pt_best_pct = -1.0
                best_off = 0
                best_date = grids[0][0]
                for off, (d_str, f_grid) in enumerate(grids):
                    if not allowed[d_str]:
                        continue
                    fv = float(f_grid[ri_r, ci_r]) * 100.0
                    if fv > pt_best_pct + 1e-6:
                        pt_best_pct = fv
                        best_off = off
                        best_date = d_str
                if pt_best_pct < 0.0:
                    pt_best_pct = pt_t0_pct
                pt_delta = pt_best_pct - pt_t0_pct
                if pt_best_pct < 5.0 and pt_delta < 1.0:
                    continue

                candidates.append({
                    "zone_name": self.cfg.name,
                    "short_name": getattr(self.cfg, "short_name", self.cfg.name),
                    "lon": lon_r,
                    "lat": lat_r,
                    "elev_m": round(float(self.static["dem"][ri_r, ci_r]), 0),
                    "today_pct": round(pt_t0_pct, 1),
                    "future_peak_pct": round(pt_best_pct, 1),
                    "delta_pct": round(pt_delta, 1),
                    "peak_day_offset": best_off,
                    "peak_date": best_date,
                })

        # Sort primarily by positive improvement (delta_pct), secondarily by future peak potential
        improving = [c for c in candidates if c["delta_pct"] >= 1.5]
        if improving:
            improving.sort(key=lambda x: (x["delta_pct"], x["future_peak_pct"]), reverse=True)
            chosen = improving[:top_n]
            mode = "improving"
        else:
            candidates.sort(key=lambda x: x["future_peak_pct"], reverse=True)
            chosen = candidates[:top_n]
            mode = "best_resilient"

        out_imp = {
            "zone_name": self.cfg.name,
            "mode": mode,
            "weather_source": full_series.source,
            "weather_source_label": _public_weather_source_label(full_series.source),
            "weather_mode": _classify_weather_mode(full_series.source),
            "sectors": chosen,
        }
        if not use_live_weather or imp_key[3] == self._live_mode():
            with self._cache_lock:
                self._improving_cache[imp_key] = out_imp
                if len(self._improving_cache) > 64:
                    self._improving_cache.popitem(last=False)
        return out_imp

    def get_weather_status(self) -> Dict[str, Any]:
        """Return configuration status of live weather connectors (AEMET & Open-Meteo)."""
        exp_info = get_aemet_key_expiry()
        return {
            "aemet_configured": AEMETClient().is_configured,
            "aemet_key_present": exp_info["configured"],
            "aemet_expires_on": exp_info["expires_on"],
            "aemet_days_remaining": exp_info["days_remaining"],
            "aemet_is_expired": exp_info["is_expired"],
            "aemet_expiring_soon": exp_info["expiring_soon"],
            "aemet_stations": self.cfg.data_sources.get("aemet_stations", []),
            "open_meteo_available": True,
        }

    def evaluate(
        self,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
    ) -> Dict[str, np.ndarray]:
        if species not in self.profiles:
            raise ValueError(f"Unknown species '{species}'. Available: {list(self.profiles.keys())}")

        target_iso = target_date[:10]
        effective_base = self._resolve_effective_base_date(
            target_iso,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )
        # «climatology» is the ten-year one under its old name: the same maps
        mode = self._live_mode() if use_live_weather else "climatology_10y" if scenario == "climatology" else scenario
        cache_key = (species, target_iso, mode, effective_base)
        bundle = self._evaluate_shared(cache_key, species, target_iso, scenario, use_live_weather, effective_base)
        records = self._findings_here(species)
        if not records:
            return bundle

        def personal_layer() -> Dict[str, np.ndarray]:
            guild = str(self.profiles[species].get("guild", "ectomycorrhizal_mixed"))
            st_adj, dyn_adj, final_adj, boost_pct = self._apply_findings_update(
                records, target_iso, bundle["static_habitat"], bundle["dynamic_fruiting"], guild=guild,
            )
            return {
                "static_habitat": st_adj,
                "dynamic_fruiting": dyn_adj,
                "final_suitability": final_adj,
                "findings_boost_pct": boost_pct,
            }

        layer = self._personal_cache.get_or_make(
            (*cache_key, findings_key(records)), personal_layer, keep=lambda _: not use_live_weather or mode == self._live_mode())
        return {**bundle, **layer}

    def _evaluate_shared(
        self, cache_key: Tuple[Any, ...], species: str, target_iso: str, scenario: str, use_live_weather: bool,
        effective_base: Optional[str],
    ) -> Dict[str, np.ndarray]:
        """The map without anybody's findings, cached for everyone."""
        return self._result_cache.get_or_make(
            cache_key, lambda: self._evaluate_now(species, target_iso, scenario, use_live_weather, effective_base),
            keep=lambda _: not use_live_weather or cache_key[2] == self._live_mode(),
        )

    def _evaluate_now(
        self, species: str, target_iso: str, scenario: str, use_live_weather: bool, effective_base: Optional[str]
    ) -> Dict[str, np.ndarray]:
        doy, solar_key = _doy_to_solar_key(target_iso)
        profile = self.profiles[species]
        weather = self._get_weather_for_date(
            target_iso,
            scenario=scenario,
            use_live_weather=use_live_weather,
            base_date=effective_base,
        )

        if use_live_weather and int((profile.get("fruiting_rule") or {}).get("rain_days", 0)) > len(weather.dates):
            weather = self._with_prior_rain(weather)

        static_res = self._get_static_habitat(species, solar_key)
        if _classify_weather_mode(weather.source) == "climatology" and self._load_10y_archive() is not None:
            window = scenario if scenario in ("climatology_2y", "climatology_5y") else "climatology_10y"
            micro, dyn_res = self._typical_day(species, target_iso, window, static_res["static_habitat"])
        else:
            micro = self._microclimate(weather, solar_key, profile)
            dyn_res = compute_dynamic_fruiting(static_res["static_habitat"], micro, profile, doy=doy)
            if use_live_weather:
                level = self._when_level(species, target_iso, weather)
                dyn_res = self._blend_when(species, dyn_res, static_res["static_habitat"], weather, doy, level)

        final = np.clip(static_res["static_habitat"] * dyn_res["dynamic_fruiting"], 0.0, 1.0).astype(np.float32)
        return {
            **static_res,
            **micro,
            **dyn_res,
            "final_suitability": final,
            "findings_boost_pct": np.broadcast_to(np.float32(0.0), final.shape),
            "solar_active": self.static[solar_key],
        }

    def _live_mode(self) -> str:
        """Part of the key of what is computed from live weather. While the months before cannot be read, a different one:
        those scores do without them, and must not stay when they can be read again."""
        return live_edition() + ("-sin-meses" if time.monotonic() < self._months_pause_until else "")

    def _months_before(self, target_iso: str) -> Optional[Dict[str, Dict[str, Any]]]:
        """Stored weather of the three months before a date. A failed read leaves the whole comarca without it for a
        minute, so that no curve has some days with the frozen model and some without."""
        if time.monotonic() < self._months_pause_until:
            return None
        first = date.fromisoformat(target_iso) - timedelta(days=shadow.HISTORY_DAYS)
        # Fixed blocks of days, so that the eleven dates of a forecast share the same one or two reads
        block = date.fromordinal(first.toordinal() // 16 * 16)
        zone_id = str(getattr(self.cfg, "zone_id", "guadarrama_lozoya"))
        try:
            return self._weather_store.load_rows(zone_id, block.isoformat(), (block + timedelta(days=95)).isoformat())
        except Exception:
            self._months_pause_until = time.monotonic() + 60.0
            return None

    def _evaluate_days(
        self, species: str, series: DailyWeatherSeries, base_iso: str, days: int, scenario: str, use_live_weather: bool
    ) -> Iterator[Tuple[str, float, Dict[str, np.ndarray]]]:
        """Date, rain and maps of each day from `base_iso` to `days` later. Past the end of the forecast, what is usual."""
        base_dt = date.fromisoformat(base_iso)
        dates = [(base_dt + timedelta(days=k)).isoformat() for k in range(days + 1)]
        if use_live_weather and when_blend.uses_blend(self.profiles[species]):
            for d in dates:
                self._months_before(d)  # all read before the first map: either every day has them or none does
        base_idx = series.dates.index(base_iso) if base_iso in series.dates else max(0, len(series.dates) - 1 - days)
        for k, d in enumerate(dates):
            if base_idx + k < len(series.dates):
                d = series.dates[base_idx + k]
                rain = float(series.precip_mm[base_idx + k])
                res = self.evaluate(species, d, scenario, use_live_weather, base_date=base_iso)
            else:
                rain = float(self.get_weather(d, scenario="climatology").precip_mm[-1])
                res = self.evaluate(species, d, "climatology")
            yield d, rain, res

    def _when_level(self, species: str, target_iso: str, weather: DailyWeatherSeries) -> Optional[float]:
        """Level of the frozen season-and-year model for a real date, or None if any of its 90 days is missing."""
        zone_id = str(getattr(self.cfg, "zone_id", "guadarrama_lozoya"))
        if not when_blend.uses_blend(self.profiles[species]) or weather.temp_min_c is None or weather.dates[-1] != target_iso:
            return None
        rows = self._months_before(target_iso)
        if rows is None:
            return None
        before = date.fromisoformat(weather.dates[0])
        first = date.fromisoformat(target_iso) - timedelta(days=shadow.HISTORY_DAYS)
        days = [(first + timedelta(days=i)).isoformat() for i in range((before - first).days)]
        old = [rows.get(d) or {} for d in days]
        if any(r.get(k) is None for r in old for k in ("precip_mm", "temp_2m_c", "temp_min_c", "ref_elevation_m")):
            return None
        shift = np.array([-0.0065 * (weather.ref_elevation_m - float(r["ref_elevation_m"])) for r in old])
        col = lambda k: np.array([float(r[k]) for r in old])  # noqa: E731
        months = replace(
            weather, dates=days + list(weather.dates), precip_mm=np.concatenate([col("precip_mm"), weather.precip_mm]),
            temp_2m_c=np.concatenate([col("temp_2m_c") + shift, weather.temp_2m_c]),
            temp_min_c=np.concatenate([col("temp_min_c") + shift, weather.temp_min_c]),
        )
        return when_blend.level_from_weather(zone_id, species, months, target_iso)

    def _blend_when(
        self, species: str, dyn: Dict[str, np.ndarray], habitat: np.ndarray, weather: DailyWeatherSeries, doy: int, level: Optional[float]
    ) -> Dict[str, np.ndarray]:
        """Multiply every slope by the same factor (model/when_blend.py). Without a level nothing changes."""
        profile = self.profiles[species]
        if level is None or not when_blend.uses_blend(profile):
            return dyn
        reference, limit = when_blend.reference_fruiting(str(self.cfg.zone_id), weather, profile, doy)
        return when_blend.apply(dyn, habitat, when_blend.factor(reference, level), limit, level)

    def formula_alone(self, species: str, target_date: str, base_date: str) -> Dict[str, np.ndarray]:
        """The live map of a boletus before the frozen model touches it. Only for the daily log of `sync_weather_store.py`."""
        profile = self.profiles[species]
        doy, solar_key = _doy_to_solar_key(target_date)
        weather = self._get_weather_for_date(target_date, use_live_weather=True, base_date=base_date)
        micro = self._microclimate(weather, solar_key, profile)
        return compute_dynamic_fruiting(self._get_static_habitat(species, solar_key)["static_habitat"], micro, profile, doy=doy)

    def _past_level(self, species: str, year: int, doy: int) -> Optional[float]:
        if not when_blend.uses_blend(self.profiles[species]):
            return None
        return when_blend.level_in_past_year(str(getattr(self.cfg, "zone_id", "")), species, year, doy)

    _HIST_10Y_ARCHIVE_CACHE: Dict[str, Tuple[float, Optional[Dict[str, Any]]]] = {}
    _HIST_10Y_ARCHIVE_LOCK = threading.Lock()

    def _load_10y_archive(self) -> Optional[Dict[str, Any]]:
        zone_id = str(getattr(self.cfg, "zone_id", None) or "guadarrama_lozoya")
        # Shipped with the code (scripts/build_climate_archive.py): every machine gives the same answer
        shipped = DATA_DIR / "climate" / f"{zone_id}_2016_2025.json.gz"
        if shipped.exists():
            with self._HIST_10Y_ARCHIVE_LOCK:
                cached_shipped = self._HIST_10Y_ARCHIVE_CACHE.get(zone_id)
                if cached_shipped is not None:
                    return cached_shipped[1]
            loaded_shipped = json.loads(gzip.decompress(shipped.read_bytes()))
            with self._HIST_10Y_ARCHIVE_LOCK:
                self._HIST_10Y_ARCHIVE_CACHE[zone_id] = (0.0, loaded_shipped)
            return loaded_shipped
        hist_dir = DATA_DIR / "weather_cache" / "historical_10y"
        cand_path: Optional[Path] = None
        if hist_dir.exists():
            candidates = sorted(hist_dir.glob(f"{zone_id}_*.json"), reverse=True)
            if candidates:
                cand_path = candidates[0]
        if cand_path is None:
            return None
        try:
            mtime = cand_path.stat().st_mtime
        except OSError:
            return None
        with self._HIST_10Y_ARCHIVE_LOCK:
            cached = self._HIST_10Y_ARCHIVE_CACHE.get(zone_id)
        if cached is not None and cached[0] == mtime:
            return cached[1]
        loaded: Optional[Dict[str, Any]] = None
        try:
            raw = json.loads(cand_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("records"), dict) and raw["records"]:
                loaded = raw
        except (OSError, json.JSONDecodeError):
            loaded = None
        with self._HIST_10Y_ARCHIVE_LOCK:
            self._HIST_10Y_ARCHIVE_CACHE[zone_id] = (mtime, loaded)
        return loaded

    def _typical_years(self, target_iso: str, scenario: str) -> List[DailyWeatherSeries]:
        """Real weather of the same 29 days in each of the last 10 (or 5, or 2) years of the archive."""
        archive = self._load_10y_archive()
        if archive is None:
            return []
        window = {"climatology_2y": 2, "climatology_5y": 5}.get(scenario, 10)
        records = archive["records"]
        end = date.fromisoformat(target_iso[:10])
        warmup, keep = PRIOR_RAIN_DAYS, 29
        out: List[DailyWeatherSeries] = []
        for yr in range(int(archive["start_year"]), int(archive["end_year"]) + 1)[-window:]:
            anchor = date(yr, end.month, min(end.day, _calendar.monthrange(yr, end.month)[1]))
            days = [anchor - timedelta(days=i) for i in range(warmup + keep - 1, -1, -1)]
            rows = [records.get(d.isoformat()) for d in days]
            if any(r is None or None in r for r in rows):
                continue  # the first January lacks its previous December
            t, tn, rain, wind, et0 = np.array(rows, dtype=np.float64).T
            soil = np.empty(len(days))
            cur = t[0] + soil_offset_c(days[0])
            for i, d in enumerate(days):
                cur = 0.72 * cur + 0.28 * (t[i] + soil_offset_c(d))
                soil[i] = cur
            wet = np.convolve(rain, np.exp(-np.arange(16) * 0.11), mode="full")[: len(days)]
            moist = np.clip(0.16 + wet * 0.0046 - 0.016 * (np.maximum(et0, 0.3) - 1.5), 0.09, 0.44)
            cut = slice(warmup, None)
            out.append(DailyWeatherSeries(
                dates=[d.isoformat() for d in days[cut]], precip_mm=rain[cut], temp_2m_c=t[cut], soil_temp_c=soil[cut],
                soil_moisture=moist[cut], wind_kmh=wind[cut], et0_mm=et0[cut],
                ref_elevation_m=float(archive.get("elevation_m", 1250.0)), source=f"hist-archive-{yr}", temp_min_c=tn[cut],
                prior_precip_mm=rain[:warmup]))
        return out

    def _typical_week(self, species: str, week: int, scenario: str) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray], np.ndarray]:
        """Model run on the same week of every archived year: (mean microclimate, mean scores, fruiting of each year).

        Arrays are cached compactly (float16 for micro/dyn means, uint8 [0..255] for per-year fruiting)
        with an LRU cap of 6 entries per zone (covers a full 5-week calendar month without thrashing) to bound Cloud Run RAM.
        """
        return self._typical_cache.get_or_make((species, week, scenario), lambda: self._run_typical_week(species, week, scenario))

    def _run_typical_week(self, species: str, week: int, scenario: str) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray], np.ndarray]:
        day = (date(2025, 1, 4) + timedelta(days=7 * week)).isoformat()
        day_doy, solar_key = _doy_to_solar_key(day)
        profile = self.profiles[species]
        habitat = self._get_static_habitat(species, solar_key)["static_habitat"]
        years = self._typical_years(day, scenario)
        # The calendar shows the last 10, 5 and 2 years: the short ones come for free out of the long one
        last_year = int(self._load_10y_archive()["end_year"])
        short = {f"dynamic_fruiting_{n}y": n for n in (5, 2)} if scenario == "climatology_10y" else {}
        micro: Dict[str, np.ndarray] = {}
        dyn: Dict[str, np.ndarray] = {}
        counts: Dict[str, int] = {}
        each = np.empty((len(years), *habitat.shape), dtype=np.uint8)
        for i, w in enumerate(years):
            m = downscale_microclimate(self.static, w, solar_key=solar_key, profile=profile, terrain=self._terrain(solar_key, w.ref_elevation_m))
            d = compute_dynamic_fruiting(habitat, m, profile, doy=day_doy)
            d = self._blend_when(species, d, habitat, w, day_doy, self._past_level(species, int(w.dates[-1][:4]), day_doy))
            each[i] = np.rint(np.clip(d["dynamic_fruiting"], 0.0, 1.0) * 255.0).astype(np.uint8)
            d.update({k: d["dynamic_fruiting"] for k, n in short.items() if int(w.dates[-1][:4]) > last_year - n})
            for total, part in ((micro, m), (dyn, d)):
                for k, v in part.items():
                    v = v[:1, :1] if v.strides == (0, 0) else v  # the same number on every slope
                    total[k] = total[k] + v if k in total else v.astype(np.float32)
                    counts[k] = counts.get(k, 0) + 1
        return (
            {k: (v / np.float32(counts[k])).astype(np.float16) for k, v in micro.items()},
            {k: (v / np.float32(counts[k])).astype(np.float16) for k, v in dyn.items()},
            each,
        )

    def _nearest_weeks(self, species: str, target_iso: str, scenario: str) -> List[Tuple[np.float32, Any]]:
        """The typical weeks around a date with their weight: a triangle of two weeks at each side."""
        doy = min(date.fromisoformat(target_iso[:10]).timetuple().tm_yday, 365)
        pos = (doy - 4) / 7.0
        weights: Dict[int, float] = {}
        for k in range(math.floor(pos) - 1, math.floor(pos) + 3):
            w = 1.0 - abs(pos - k) / 2.0
            if w > 1e-6:
                weights[k % 52] = weights.get(k % 52, 0.0) + w
        total = sum(weights.values())
        return [(np.float32(w / total), self._typical_week(species, week, scenario)) for week, w in weights.items()]

    def best_legal_spot(
        self, res: Dict[str, np.ndarray], day_iso: str, custom_circle: Optional[Tuple[float, float, float]] = None
    ) -> Tuple[float, float, float, float]:
        """Score, longitude, latitude and altitude of the best cell where one may pick that day.

        Days closed by the weekday rule keep their score: the calendar marks them and does not recommend them.
        """
        mask = self.legal_grid(day_iso, weekly=False) != 0
        area = self._area_mask(custom_circle)
        if area is not None:
            mask = mask & area
        if not np.any(mask):
            bb = self.cfg.bbox_wgs84
            lon, lat = custom_circle[:2] if custom_circle else (0.5 * (bb.min_lon + bb.max_lon), 0.5 * (bb.min_lat + bb.max_lat))
            return 0.0, round(float(lon), 5), round(float(lat), 5), 0.0
        suit = res["final_suitability"]
        r, c = divmod(int(np.argmax(np.where(mask, suit, -1.0))), suit.shape[1])
        if suit[r, c] <= 0.0:  # nothing that day: the best wood, at least
            r, c = divmod(int(np.argmax(np.where(mask, res["static_habitat"], -1.0))), suit.shape[1])
        x, y = self.grid.rowcol_to_xy(np.array([r]), np.array([c]))
        lon, lat = utm30n_to_wgs84(x, y)
        return round(float(suit[r, c]) * 100.0, 1), round(float(lon[0]), 5), round(float(lat[0]), 5), round(float(self.static["dem"][r, c]), 0)

    def usual_best_spot(
        self, species: str, target_iso: str, years: int, custom_circle: Optional[Tuple[float, float, float]] = None
    ) -> Tuple[float, float, float, float]:
        return self.usual_best_spots(species, target_iso, (years,), custom_circle)[years]

    def usual_best_spots(
        self,
        species: str,
        target_iso: str,
        windows: Tuple[int, ...] = (2, 5, 10),
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[int, Tuple[float, float, float, float]]:
        """Compute `usual_best_spot` for all requested year windows on one date without repeating mask/week work."""
        ckey = self._circle_key(custom_circle)
        out: Dict[int, Tuple[float, float, float, float]] = {}
        missing: List[int] = []
        with self._cache_lock:
            for years in windows:
                key = (species, target_iso, years, ckey)
                if key in self._usual_spots:
                    self._usual_spots.move_to_end(key)
                    out[years] = self._usual_spots[key]
                else:
                    missing.append(years)
        if not missing:
            return out

        mask = self.legal_grid(target_iso, weekly=False) != 0
        area = self._area_mask(custom_circle)
        if area is not None:
            mask = mask & area
        if not np.any(mask):
            bb = self.cfg.bbox_wgs84
            lon, lat = (
                custom_circle[:2]
                if custom_circle
                else (0.5 * (bb.min_lon + bb.max_lon), 0.5 * (bb.min_lat + bb.max_lat))
            )
            zero_spot = (0.0, round(float(lon), 5), round(float(lat), 5), 0.0)
            with self._cache_lock:
                for years in missing:
                    key = (species, target_iso, years, ckey)
                    self._usual_spots[key] = zero_spot
                    out[years] = zero_spot
                while len(self._usual_spots) > 2000:
                    self._usual_spots.popitem(last=False)
            return out

        habitat = self._get_static_habitat(species, _doy_to_solar_key(target_iso)[1])["static_habitat"]
        weeks = self._nearest_weeks(species, target_iso, "climatology_10y")
        valid_flat = np.flatnonzero(mask.ravel())
        hab_valid = habitat.ravel()[valid_flat]
        best_hab_flat = int(valid_flat[int(np.argmax(hab_valid))])
        cols = habitat.shape[1]
        dem = self.static["dem"]
        computed: Dict[int, Tuple[float, float, float, float]] = {}
        for years in missing:
            name = "dynamic_fruiting" if years == 10 else f"dynamic_fruiting_{years}y"
            fruiting_valid: Any = None
            for f, (_, dyn, _) in weeks:
                arr = dyn[name]
                term = (
                    (f * np.float32(arr.flat[0]))
                    if arr.size == 1
                    else (f * arr.ravel()[valid_flat].astype(np.float32))
                )
                fruiting_valid = term if fruiting_valid is None else (fruiting_valid + term)
            suit_valid = np.clip(hab_valid * fruiting_valid, 0.0, 1.0)
            best_i = int(np.argmax(suit_valid))
            best_val = float(suit_valid[best_i])
            flat_idx = int(valid_flat[best_i]) if best_val > 0.0 else best_hab_flat
            r, c = divmod(flat_idx, cols)
            x, y = self.grid.rowcol_to_xy(np.array([r]), np.array([c]))
            lon, lat = utm30n_to_wgs84(x, y)
            computed[years] = (
                round(best_val * 100.0, 1),
                round(float(lon[0]), 5),
                round(float(lat[0]), 5),
                round(float(dem[r, c]), 0),
            )
        with self._cache_lock:
            for years, spot in computed.items():
                key = (species, target_iso, years, ckey)
                self._usual_spots[key] = spot
                out[years] = spot
            while len(self._usual_spots) > 2000:
                self._usual_spots.popitem(last=False)
        return out

    def _typical_day(
        self, species: str, target_iso: str, scenario: str, habitat: np.ndarray
    ) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]:
        """What is usual around a date: the model run year by year, then averaged over the nearest weeks.

        Averaging the weather first makes an autumn that never happened: drizzle every day, no drought and no frost, which
        scored 99.9 % on every day of October. `good_years` counts the years with an optimal score (GOOD_DAY) around the date.
        """
        doy = min(date.fromisoformat(target_iso[:10]).timetuple().tm_yday, 365)
        weeks = self._nearest_weeks(species, target_iso, scenario)

        def average(part: int) -> Dict[str, np.ndarray]:
            out: Dict[str, np.ndarray] = {}
            for f, maps in weeks:
                for k, v in maps[part].items():
                    if k in ("dynamic_fruiting_5y", "dynamic_fruiting_2y"):  # only for `usual_best_spots`
                        continue
                    vf = v.astype(np.float32)
                    out[k] = out[k] + f * vf if k in out else f * vf
            return {k: v if v.shape == habitat.shape else np.broadcast_to(v, habitat.shape) for k, v in out.items()}

        profile = self.profiles[species]
        alike = species_signals(profile), species if profile.get("fruiting_rule") else None
        micro = self._weather_maps.get_or_make(("typical", scenario, doy, *alike), lambda: average(0))
        dyn = average(1)
        each: Any = 0.0
        for f, (_, _, y) in weeks:
            each = each + f * (y.astype(np.float32) / np.float32(255.0))
        dyn["good_years"] = (each * habitat >= GOOD_DAY).sum(axis=0, dtype=np.uint8)
        dyn["n_years"] = np.array(len(each))
        return micro, dyn

    def _build_historical_window_series(
        self,
        target_iso: str,
        window_years: int = 10,
        forecast_days: int = 0,
    ) -> Optional[DailyWeatherSeries]:
        """Build a real 29d(+forecast) historical DailyWeatherSeries averaged over the last N years (2/5/10y)."""
        archive = self._load_10y_archive()
        if archive is None:
            return None
        records: Dict[str, List[Any]] = archive.get("records") or {}
        if not records:
            return None

        base_end = date.fromisoformat(target_iso[:10])
        base_n = 29
        extra_n = max(int(forecast_days), 0)
        total_n = base_n + extra_n
        full_n = max(total_n, base_n + 14)
        start_d = base_end - timedelta(days=base_n - 1)
        dates = [(start_d + timedelta(days=i)).isoformat() for i in range(total_n)]

        start_yr = int(archive.get("start_year", 2016))
        end_yr = int(archive.get("end_year", 2025))
        all_years = list(range(start_yr, end_yr + 1))
        w = max(1, min(int(window_years), len(all_years)))
        sel_years = all_years[-w:]
        ref_elev = float(archive.get("elevation_m", 1250.0))

        t_buckets: List[List[float]] = [[] for _ in range(full_n)]
        tn_buckets: List[List[float]] = [[] for _ in range(full_n)]
        p_buckets: List[List[float]] = [[] for _ in range(full_n)]
        w_buckets: List[List[float]] = [[] for _ in range(full_n)]
        et_buckets: List[List[float]] = [[] for _ in range(full_n)]

        for yr in sel_years:
            anchor = date(yr, base_end.month, min(base_end.day, _calendar.monthrange(yr, base_end.month)[1]))
            for idx_k in range(full_n):
                off = idx_k - (base_n - 1)
                d_k = (anchor + timedelta(days=off)).isoformat()
                rec = records.get(d_k)
                if not rec or rec[0] is None:
                    continue
                tm = float(rec[0])
                tn = float(rec[1]) if rec[1] is not None else (tm - 4.0)
                pr = max(0.0, float(rec[2])) if rec[2] is not None else 0.0
                wi = max(0.0, float(rec[3])) if rec[3] is not None else 10.0
                et = max(0.3, float(rec[4])) if rec[4] is not None else 2.0
                t_buckets[idx_k].append(tm)
                tn_buckets[idx_k].append(tn)
                p_buckets[idx_k].append(pr)
                w_buckets[idx_k].append(wi)
                et_buckets[idx_k].append(et)

        if not any(t_buckets):
            return None

        fallback_t = float(np.mean([v for b in t_buckets for v in b]))
        fallback_tn = float(np.mean([v for b in tn_buckets for v in b]))
        temp_vals = np.array([float(np.mean(b)) if b else fallback_t for b in t_buckets], dtype=np.float64)
        tmin_vals = np.array([float(np.mean(b)) if b else fallback_tn for b in tn_buckets], dtype=np.float64)
        precip_vals = np.array([float(np.mean(b)) if b else 0.0 for b in p_buckets], dtype=np.float64)
        wind_vals = np.array([float(np.mean(b)) if b else 10.0 for b in w_buckets], dtype=np.float64)
        et0_vals = np.array([float(np.mean(b)) if b else 2.0 for b in et_buckets], dtype=np.float64)

        # Gentle 3-day smoothing preserves realistic synoptic curves without diluting rain totals
        kernel = np.array([0.22, 0.56, 0.22], dtype=np.float64)
        raw_p_sum = float(np.sum(precip_vals))
        temp_vals = np.convolve(np.pad(temp_vals, 1, mode="edge"), kernel, mode="valid")
        tmin_vals = np.convolve(np.pad(tmin_vals, 1, mode="edge"), kernel, mode="valid")
        precip_vals = np.convolve(np.pad(precip_vals, 1, mode="edge"), kernel, mode="valid")
        if float(np.sum(precip_vals)) > 0:
            precip_vals *= raw_p_sum / float(np.sum(precip_vals))
        wind_vals = np.convolve(np.pad(wind_vals, 1, mode="edge"), kernel, mode="valid")

        offsets = [soil_offset_c(start_d + timedelta(days=i)) for i in range(full_n)]
        soil_temp = np.empty(full_n, dtype=np.float64)
        st_cur = float(temp_vals[0]) + offsets[0]
        for i in range(full_n):
            st_cur = 0.72 * st_cur + 0.28 * (float(temp_vals[i]) + offsets[i])
            soil_temp[i] = st_cur
        rain_decay = np.convolve(precip_vals, np.exp(-np.arange(16) * 0.11), mode="full")[:full_n]
        soil_moist = np.clip(0.16 + rain_decay * 0.0046 - 0.016 * (et0_vals - 1.5), 0.09, 0.44)

        source = f"{'era5' if str(archive.get('source', '')).startswith('ERA5') else 'aemet'}-climatologia-{w}y-{sel_years[0]}-{sel_years[-1]}"
        return DailyWeatherSeries(
            dates=dates,
            precip_mm=precip_vals[:total_n],
            temp_2m_c=temp_vals[:total_n],
            soil_temp_c=soil_temp[:total_n],
            soil_moisture=soil_moist[:total_n],
            wind_kmh=wind_vals[:total_n],
            et0_mm=et0_vals[:total_n],
            ref_elevation_m=ref_elev,
            source=source,
            temp_min_c=tmin_vals[:total_n],
        )

    def compute_historical_multi_year_bands(
        self,
        species: str,
        year: int,
        month: int,
        legal_mask: Optional[np.ndarray] = None,
        windows: Tuple[int, ...] = (2, 5, 10),
    ) -> Optional[Dict[str, Any]]:
        """Compute genuine multi-year (2y / 5y / 10y) daily Boletaculo means & inter-annual bands.

        Evaluates each individual historical year (e.g. 2016..2025) over a stratified legal-pixel
        subset covering every 100 m elevation band so results match full-grid legal maxima in ~25 ms.
        """
        if species not in self.profiles:
            return None
        archive = self._load_10y_archive()
        if archive is None:
            return None

        mask_key = "default"
        if legal_mask is not None:
            mask_key = hashlib.md5(np.ascontiguousarray(legal_mask, dtype=np.bool_).tobytes()).hexdigest()[:12]
        cache_key = (species, int(year), int(month), mask_key, tuple(windows))
        with self._cache_lock:
            if cache_key in self._hist_multiyear_cache:
                self._hist_multiyear_cache.move_to_end(cache_key)
                return self._hist_multiyear_cache[cache_key]

        records: Dict[str, List[Any]] = archive["records"]
        ref_elev = float(archive.get("elevation_m", 1250.0))
        start_yr = int(archive.get("start_year", 2016))
        end_yr = int(archive.get("end_year", 2025))
        all_years = [yr for yr in range(start_yr, end_yr + 1) if f"{yr}-{month:02d}-15" in records]
        if not all_years:
            return None

        n_days = _calendar.monthrange(year, month)[1]
        mid_iso = f"{year}-{month:02d}-{min(15, n_days):02d}"
        _, solar_key = _doy_to_solar_key(mid_iso)
        profile = self.profiles[species]
        static_res = self._get_static_habitat(species, solar_key)
        stat_hab = static_res["static_habitat"]
        dem = self.static["dem"]
        solar_full = self.static.get(solar_key, self.static["solar_mid_autumn"]).astype(np.float64)
        solar_stats = (float(np.mean(solar_full)), max(float(np.std(solar_full)), 0.25))

        if legal_mask is None:
            eff_mask = self.legal_grid(mid_iso, weekly=False) != 0
        else:
            eff_mask = legal_mask.astype(bool)

        valid_flat = np.flatnonzero(eff_mask.ravel())
        if valid_flat.size == 0:
            return None

        hab_flat = stat_hab.ravel()
        dem_flat = dem.ravel()
        selected_idx_list: List[np.ndarray] = []

        # Top 60 overall legal habitat pixels
        top_n = min(60, valid_flat.size)
        top_overall = valid_flat[np.argpartition(hab_flat[valid_flat], -top_n)[-top_n:]]
        selected_idx_list.append(top_overall)

        # Stratified top 25 legal pixels per 100 m elevation band (captures warm high-slope & cold low-slope optima)
        elev_bins = np.floor(dem_flat[valid_flat] / 100.0).astype(np.int32)
        for eb in np.unique(elev_bins):
            bin_pixels = valid_flat[elev_bins == eb]
            k = min(25, bin_pixels.size)
            if k <= 0:
                continue
            if bin_pixels.size <= k:
                selected_idx_list.append(bin_pixels)
            else:
                selected_idx_list.append(bin_pixels[np.argpartition(hab_flat[bin_pixels], -k)[-k:]])

        sel_idx = np.unique(np.concatenate(selected_idx_list))
        sub_hab = hab_flat[sel_idx].astype(np.float32)
        sub_static = {
            "dem": self.static["dem"].ravel()[sel_idx],
            "twi": self.static["twi"].ravel()[sel_idx],
            "fcc_pct": self.static["fcc_pct"].ravel()[sel_idx],
            "wind_exposure": self.static["wind_exposure"].ravel()[sel_idx],
            "soil_sand_pct": self.static["soil_sand_pct"].ravel()[sel_idx],
            "solar_mid_autumn": self.static["solar_mid_autumn"].ravel()[sel_idx],
            solar_key: solar_full.ravel()[sel_idx],
        }

        # Precompute per-year daily suitability across all days of the month
        warmup_days = 44  # 28d API/microclimate lookback + 16d soil-inertia warmup
        per_day_by_yr: Dict[int, List[float]] = {dnum: [] for dnum in range(1, n_days + 1)}
        used_years: List[int] = []

        for yr in all_years:
            yr_n_days = _calendar.monthrange(yr, month)[1]
            span_start = date(yr, month, 1) - timedelta(days=warmup_days)
            span_end = date(yr, month, yr_n_days)
            total_span = (span_end - span_start).days + 1

            t_arr = np.empty(total_span, dtype=np.float64)
            tmin_arr = np.empty(total_span, dtype=np.float64)
            p_arr = np.empty(total_span, dtype=np.float64)
            w_arr = np.empty(total_span, dtype=np.float64)
            et_arr = np.empty(total_span, dtype=np.float64)
            d_isos: List[str] = []

            valid_pts = 0
            last_t = 10.0
            for i in range(total_span):
                d_iso = (span_start + timedelta(days=i)).isoformat()
                d_isos.append(d_iso)
                rec = records.get(d_iso)
                if rec and rec[0] is not None:
                    tm = float(rec[0])
                    tn = float(rec[1]) if rec[1] is not None else (tm - 4.0)
                    pr = max(0.0, float(rec[2])) if rec[2] is not None else 0.0
                    wi = max(0.0, float(rec[3])) if rec[3] is not None else 10.0
                    et = max(0.3, float(rec[4])) if rec[4] is not None else 2.0
                    last_t = tm
                    valid_pts += 1
                else:
                    tm, tn, pr, wi, et = last_t, last_t - 4.0, 0.0, 10.0, 2.0
                t_arr[i] = tm
                tmin_arr[i] = tn
                p_arr[i] = pr
                w_arr[i] = wi
                et_arr[i] = et

            if valid_pts < int(total_span * 0.7):
                continue

            # Continuous soil temperature & moisture evolution (identical physics to monthly climatology)
            offsets = [soil_offset_c(span_start + timedelta(days=i)) for i in range(total_span)]
            st_arr = np.empty(total_span, dtype=np.float64)
            st_cur = float(t_arr[0]) + offsets[0]
            for i in range(total_span):
                st_cur = 0.72 * st_cur + 0.28 * (float(t_arr[i]) + offsets[i])
                st_arr[i] = st_cur
            rain_decay = np.convolve(p_arr, np.exp(-np.arange(16) * 0.11), mode="full")[:total_span]
            sm_arr = np.clip(0.16 + rain_decay * 0.0046 - 0.016 * (et_arr - 1.5), 0.09, 0.44)

            used_years.append(yr)
            for dnum in range(1, n_days + 1):
                eff_d = min(dnum, yr_n_days)
                end_idx = warmup_days + eff_d  # exclusive
                start_idx = end_idx - 29
                ws = DailyWeatherSeries(
                    dates=d_isos[start_idx:end_idx],
                    precip_mm=p_arr[start_idx:end_idx],
                    temp_2m_c=t_arr[start_idx:end_idx],
                    soil_temp_c=st_arr[start_idx:end_idx],
                    soil_moisture=sm_arr[start_idx:end_idx],
                    wind_kmh=w_arr[start_idx:end_idx],
                    et0_mm=et_arr[start_idx:end_idx],
                    ref_elevation_m=ref_elev,
                    source=f"hist-archive-{yr}",
                    temp_min_c=tmin_arr[start_idx:end_idx],
                    prior_precip_mm=p_arr[start_idx - PRIOR_RAIN_DAYS : start_idx],
                )
                micro = downscale_microclimate(
                    sub_static,
                    ws,
                    solar_key=solar_key,
                    solar_stats=solar_stats,
                    profile=profile,
                )
                d_doy = date(year, month, dnum).timetuple().tm_yday
                dyn_res = compute_dynamic_fruiting(sub_hab, micro, profile, doy=d_doy)
                dyn_res = self._blend_when(species, dyn_res, sub_hab, ws, d_doy, self._past_level(species, yr, d_doy))
                best_pct = float(np.max(dyn_res["final_suitability"])) * 100.0
                per_day_by_yr[dnum].append(best_pct)

        if not used_years:
            return None

        year_ranges: Dict[str, str] = {}
        avail_wins: List[int] = []
        for w in windows:
            slice_yrs = used_years[-w:] if len(used_years) >= w else used_years
            if not slice_yrs:
                continue
            avail_wins.append(int(w))
            year_ranges[f"{w}y"] = (
                f"{slice_yrs[0]}–{slice_yrs[-1]}" if len(slice_yrs) > 1 else str(slice_yrs[0])
            )

        by_date: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for dnum in range(1, n_days + 1):
            iso = date(year, month, dnum).isoformat()
            vals_all = per_day_by_yr[dnum]
            day_map: Dict[str, Dict[str, Any]] = {}
            for w in avail_wins:
                sub_vals = vals_all[-w:] if len(vals_all) >= w else vals_all
                arr = np.asarray(sub_vals, dtype=np.float64)
                mean_v = float(np.mean(arr))
                std_v = float(np.std(arr, ddof=0))
                lo_v = max(0.0, mean_v - std_v)
                hi_v = min(100.0, mean_v + std_v)
                day_map[f"{w}y"] = {
                    "pct": round(mean_v, 1),
                    "low": round(lo_v, 1),
                    "high": round(hi_v, 1),
                    "spread": round(std_v, 1),
                    "min": round(float(np.min(arr)), 1),
                    "max": round(float(np.max(arr)), 1),
                    "years": len(sub_vals),
                }
            by_date[iso] = day_map

        out = {
            "by_date": by_date,
            "meta": {
                "available_windows": avail_wins,
                "default_window": 10 if 10 in avail_wins else avail_wins[-1],
                "year_ranges": year_ranges,
                "n_years_total": len(used_years),
                "aemet_anchored": bool(archive.get("aemet_fused", False)),
                "aemet_coverage_pct": archive.get("aemet_coverage_pct"),
            },
        }
        with self._cache_lock:
            self._hist_multiyear_cache[cache_key] = out
            if len(self._hist_multiyear_cache) > 64:
                self._hist_multiyear_cache.popitem(last=False)
        return out

    def get_instant_sun(self, target_date: str, hour_solar: float) -> Tuple[np.ndarray, float, float]:
        doy, _ = _doy_to_solar_key(target_date)
        hr_q = round(hour_solar * 2.0) / 2.0
        key = (doy, hr_q)

        def light() -> Tuple[np.ndarray, float, float]:
            lat_c = 0.5 * (self.cfg.bbox_wgs84.min_lat + self.cfg.bbox_wgs84.max_lat)
            return compute_instant_illumination(
                self.static["dem"],
                self.static["slope_rad"],
                self.static["aspect_rad"],
                self.grid.resolution_m,
                doy=doy,
                hour_solar=hr_q,
                lat_deg=lat_c,
            )

        return self._sun_cache.get_or_make(key, light)

    def inspect_point(
        self,
        lon: float,
        lat: float,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        hour_solar: float = 13.0,
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
        public_api: bool = False,
    ) -> Dict[str, Any]:
        x, y = wgs84_to_utm30n(lon, lat)
        row_f, col_f = self.grid.xy_to_rowcol(float(x), float(y))
        r = int(np.rint(row_f))
        c = int(np.rint(col_f))

        if not (0 <= r < self.grid.height and 0 <= c < self.grid.width):
            dx = max(self.grid.min_x - float(x), 0.0, float(x) - self.grid.max_x)
            dy = max(self.grid.min_y - float(y), 0.0, float(y) - self.grid.max_y)
            dist_km = float(np.hypot(dx, dy)) / 1000.0
            b = self.cfg.bbox_wgs84
            # The green outline follows meridians and the maps follow the UTM grid: at some edges they fall up to 600 m short
            edge = bool(b.min_lon <= lon <= b.max_lon and b.min_lat <= lat <= b.max_lat)
            return {
                "in_bounds": False,
                "edge_without_data": edge,
                "lon": round(lon, 5),
                "lat": round(lat, 5),
                "nearest_zone": self.cfg.name,
                "distance_km": round(dist_km, 2),
                "pilot_center": [
                    round(0.5 * (b.min_lon + b.max_lon), 5),
                    round(0.5 * (b.min_lat + b.max_lat), 5),
                ],
                "message": (
                    f"Aquí no tenemos datos. El punto está dentro del recuadro de {self.cfg.name}, pero nuestros mapas acaban "
                    f"{max(int(round(dist_km * 100.0)) * 10, 10)} m antes. No sabemos si es buen sitio ni si se puede recolectar. Prueba un poco más hacia el centro."
                    if edge
                    else "Análisis restringido a zonas modeladas. Haz clic dentro del polígono piloto verde o vuelve a la zona activa."
                ),
            }

        res = self.evaluate(species, target_date, scenario, use_live_weather, base_date=base_date)
        illum, sun_elev, sun_az = self.get_instant_sun(target_date, hour_solar)
        weather = self._get_weather_for_date(
            target_date,
            scenario=scenario,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )

        profile = self.profiles[species]
        guild = str(profile.get("guild", "ectomycorrhizal_mixed"))
        host_id = int(np.rint(self.static["host_id"][r, c]))
        open_hab_id = (
            int(np.rint(self.static["open_habitat_id"][r, c]))
            if "open_habitat_id" in self.static
            else None
        )
        legal = self.legal_info(r, c, target_date)
        fire = self.fire_info(r, c)
        legal_id = legal["zone_id"]
        if profile.get("legal_note"):
            legal["species_legal_note"] = str(profile["legal_note"])
        if guild == "grassland_eryngium" and legal_id == 2:
            legal["private_pasture_notice"] = (
                "Pastizal o erial fuera de monte catalogado: verifica si es finca privada o "
                "cercada y solicita permiso del titular antes de entrar."
            )
        crowd = None
        # «Few people» must never read as an invitation to a closed or burnt place
        if "walk_min" in self.static and legal_id != 0 and not fire:
            crowd = crowding.describe_point(
                float(self.static["walk_min"][r, c]), target_date, getattr(self.cfg, "zone_id", ""), crowding.known_rain(weather))

        # Whatever can bring the score to zero is here: the lowest one is announced as what the place lacks
        factors = {
            **({"Incendio reciente": 0.0} if fire else {}),
            "Huésped vegetal": float(res["host_score"][r, c]),
            "Altitud": float(res["elev_score"][r, c]),
            "Pendiente": float(res["slope_score"][r, c]),
            "Cobertura dosel (FCC)": float(res["fcc_score"][r, c]),
            "pH suelo": float(res["ph_score"][r, c]),
        }
        if profile.get("fruiting_rule"):
            factors["Lluvia de las últimas semanas"] = float(res["api_score"][r, c])
            factors["Temperatura de las últimas semanas"] = float(res["temp_score"][r, c])
            guards = {"Heladas recientes": float(frost_guard(res["soil_temp_min_5d_c"][r, c], profile)),
                      "Viento seco": float(wind_guard(res["effective_wind_kmh"][r, c]))}
            factors.update({k: v for k, v in guards.items() if v < 1.0})  # only on the days they take something away
        else:
            factors["Humedad edáfica"] = float(res["moisture_score"][r, c])
            factors["Temperatura suelo"] = float(res["temp_score"][r, c])
            factors["Lluvia acumulada (25 días)"] = float(res["api_score"][r, c])
            factors["Choque térmico"] = float(res["shock_score"][r, c])
        if "season_score" in res:
            factors["Estacionalidad"] = float(res["season_score"][r, c])
        if "months_score" in res:
            factors["Últimos tres meses"] = float(res["months_score"][r, c])
        limiting_factor = min(factors, key=factors.get)

        if fire:
            host_label = fire["label"]
        elif guild == "grassland_eryngium" and open_hab_id is not None:
            host_label = self._open_habitat_label(open_hab_id)
        else:
            host_label = self._tree_label(r, c, host_id)

        ecology_payload: Dict[str, Any] = {
            "host_id": host_id,
            "host_label": host_label,
            "fcc_pct": round(float(self.static["fcc_pct"][r, c]), 1),
            "soil_ph": round(float(self.static["soil_ph"][r, c]), 2),
            "soil_sand_pct": round(float(self.static["soil_sand_pct"][r, c]), 1),
        }
        if open_hab_id is not None:
            ecology_payload["open_habitat_id"] = open_hab_id
            ecology_payload["open_habitat_label"] = self._open_habitat_label(open_hab_id)

        weather_label = _public_weather_source_label(weather.source)
        weather_mode = _classify_weather_mode(weather.source)
        # A future date has no single answer: say in how many recent years that day was good
        typical = {"good_years": int(res["good_years"][r, c]), "n_years": int(res["n_years"])} if "good_years" in res else {}

        frost_info = _classify_frost_risk(
            float(res["air_temp_min_c"][r, c]),
            float(res["valley_inversion_c"][r, c]),
        )

        if public_api:
            microclimate_payload: Dict[str, Any] = {
                "soil_temp_c": round(float(res["soil_temp_c"][r, c]), 1),
                "air_temp_min_c": frost_info["temp_min_c"],
                "night_frost_risk": frost_info,
                "api_mm": _round_to_bin(float(res["api_mm"][r, c]), 5.0),
                "soil_moisture_m3m3": round(float(res["soil_moisture"][r, c]), 2),
                "effective_wind_kmh": round(float(res["effective_wind_kmh"][r, c]), 1),
            }
            out: Dict[str, Any] = {
                "in_bounds": True,
                "lon": round(lon, 5),
                "lat": round(lat, 5),
                "utm_x": round(float(x), 1),
                "utm_y": round(float(y), 1),
                "species": species,
                "species_name": self.profiles[species]["scientific_name"],
                "date": target_date,
                "weather_source": weather_label,
                "weather_source_label": weather_label,
                "weather_mode": weather_mode,
                "terrain": {
                    "elevation_m": round(float(self.static["dem"][r, c]), 1),
                    "slope_deg": round(float(self.static["slope_deg"][r, c]), 1),
                    "aspect_deg": round(float(self.static["aspect_deg"][r, c]), 0),
                    "twi": round(float(self.static["twi"][r, c]), 2),
                    "solar_daily_kwh": round(float(res["solar_active"][r, c]), 2),
                    "instant_sun_illum": round(float(illum[r, c]), 2),
                    "sun_elev_deg": round(sun_elev, 1),
                    "sun_az_deg": round(sun_az, 1),
                },
                "ecology": dict(ecology_payload),
                "microclimate": microclimate_payload,
                "legal": legal,
            }
            if fire:
                out["fire"] = fire
            if crowd:
                out["crowd"] = crowd
            # Server-side redaction on prohibited zones: never emit suitability or factor breakdowns
            if legal_id != 0:
                out["scores"] = {
                    "static_habitat_pct": int(round(float(res["static_habitat"][r, c]) * 100.0)),
                    "dynamic_fruiting_pct": int(round(float(res["dynamic_fruiting"][r, c]) * 100.0)),
                    "final_suitability_pct": int(round(float(res["final_suitability"][r, c]) * 100.0)),
                    "findings_boost_pct": int(round(float(res["findings_boost_pct"][r, c]))),
                    "limiting_factor": limiting_factor,
                    "breakdown_pct": {k: _score_to_tier(v) for k, v in factors.items()},
                    **typical,
                }
            return out

        return {
            "in_bounds": True,
            "lon": round(lon, 5),
            "lat": round(lat, 5),
            "utm_x": round(float(x), 1),
            "utm_y": round(float(y), 1),
            "species": species,
            "species_name": self.profiles[species]["scientific_name"],
            "date": target_date,
            "weather_source": weather.source,
            "weather_source_label": weather_label,
            "weather_mode": weather_mode,
            "terrain": {
                "elevation_m": round(float(self.static["dem"][r, c]), 1),
                "slope_deg": round(float(self.static["slope_deg"][r, c]), 1),
                "aspect_deg": round(float(self.static["aspect_deg"][r, c]), 0),
                "twi": round(float(self.static["twi"][r, c]), 2),
                "solar_daily_kwh": round(float(res["solar_active"][r, c]), 2),
                "instant_sun_illum": round(float(illum[r, c]), 2),
                "sun_elev_deg": round(sun_elev, 1),
                "sun_az_deg": round(sun_az, 1),
            },
            "ecology": dict(ecology_payload),
            "microclimate": {
                "soil_temp_c": round(float(res["soil_temp_c"][r, c]), 1),
                "api_mm": round(float(res["api_mm"][r, c]), 1),
                "rain_pulse_10_20d_mm": round(float(res["rain_pulse_10_20d_mm"][r, c]), 1),
                "soil_moisture_m3m3": round(float(res["soil_moisture"][r, c]), 3),
                "effective_wind_kmh": round(float(res["effective_wind_kmh"][r, c]), 1),
            },
            "scores": {
                "static_habitat_pct": round(float(res["static_habitat"][r, c]) * 100.0, 1),
                "dynamic_fruiting_pct": round(float(res["dynamic_fruiting"][r, c]) * 100.0, 1),
                "final_suitability_pct": round(float(res["final_suitability"][r, c]) * 100.0, 1),
                "findings_boost_pct": round(float(res["findings_boost_pct"][r, c]), 1),
                "limiting_factor": limiting_factor,
                "breakdown_pct": {k: round(v * 100.0, 1) for k, v in factors.items()},
                **typical,
            },
            "legal": legal,
            **({"fire": fire} if fire else {}),
            **({"crowd": crowd} if crowd else {}),
            **({"walk_min": float(self.static["walk_min"][r, c])} if "walk_min" in self.static else {}),
        }

    def get_summary(
        self,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        res = self.evaluate(species, target_date, scenario, use_live_weather, base_date=base_date)
        weather = self._get_weather_for_date(
            target_date,
            scenario=scenario,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )

        suit = res["final_suitability"]
        legal = self.legal_grid(target_date)
        if self.closed_day(target_date):  # nor the strip of the next province, where that rule does not apply
            legal = np.zeros_like(legal)
        area_mask = self._area_mask(custom_circle)
        harvestable_high = (suit >= 0.55) & (legal != 0)
        if area_mask is not None:
            harvestable_high = harvestable_high & area_mask
        pixel_ha = (self.grid.resolution_m ** 2) / 10000.0

        # Aggregate top sectors on ~500m coarse blocks, selecting the true legal peak pixel
        # strictly inside the active WGS84 zone polygon so pins never fall outside the green border.
        bbox_mask = self._get_wgs84_bbox_mask()
        bb = self.cfg.bbox_wgs84
        step = max(1, int(round(500.0 / self.grid.resolution_m)))
        sectors = []
        for r0 in range(0, self.grid.height, step):
            r1 = min(self.grid.height, r0 + step)
            for c0 in range(0, self.grid.width, step):
                c1 = min(self.grid.width, c0 + step)
                block_s = suit[r0:r1, c0:c1]
                block_l = legal[r0:r1, c0:c1]
                valid = (block_l != 0) & bbox_mask[r0:r1, c0:c1]
                if area_mask is not None:
                    valid = valid & area_mask[r0:r1, c0:c1]
                if not np.any(valid):
                    continue
                valid_vals = block_s[valid]
                mean_score = float(np.mean(valid_vals))
                peak_score = float(np.max(valid_vals))
                if peak_score > 0.35:
                    # Pick the highest-suitability legal pixel inside the 500m block
                    # (tie-breaking toward block center) so clicking the sector or following
                    # Recolector+ lands on the true legal optimum of the slope.
                    valid_idx = np.argwhere(valid)
                    center_r = (r1 - r0) / 2.0
                    center_c = (c1 - c0) / 2.0
                    vals = block_s[valid_idx[:, 0], valid_idx[:, 1]]
                    dists = np.hypot(valid_idx[:, 0] - center_r, valid_idx[:, 1] - center_c)
                    best_i = int(np.argmax(vals - 1e-5 * dists))
                    rc = int(r0 + valid_idx[best_i, 0])
                    cc = int(c0 + valid_idx[best_i, 1])
                    x, y = self.grid.rowcol_to_xy(np.array([rc]), np.array([cc]))
                    lon_raw, lat_raw = utm30n_to_wgs84(x[0], y[0])
                    lon_out = round(float(lon_raw), 5)
                    lat_out = round(float(lat_raw), 5)
                    if not (bb.min_lon <= lon_out <= bb.max_lon and bb.min_lat <= lat_out <= bb.max_lat):
                        continue
                    x_chk, y_chk = wgs84_to_utm30n(lon_out, lat_out)
                    rf_chk, cf_chk = self.grid.xy_to_rowcol(float(x_chk), float(y_chk))
                    r_chk = int(np.clip(np.rint(rf_chk), 0, self.grid.height - 1))
                    c_chk = int(np.clip(np.rint(cf_chk), 0, self.grid.width - 1))
                    if int(legal[r_chk, c_chk]) == 0:
                        r_chk, c_chk = rc, cc
                    point_pct = int(round(float(suit[r_chk, c_chk]) * 100.0))
                    sectors.append({
                        "lon": lon_out,
                        "lat": lat_out,
                        "mean_suitability_pct": int(round(mean_score * 100.0)),
                        "point_suitability_pct": point_pct,
                        "elev_m": round(float(self.static["dem"][r_chk, c_chk]), 0),
                    })
        sectors.sort(key=lambda s: (s["point_suitability_pct"], s["mean_suitability_pct"]), reverse=True)

        legal_ok = ((legal != 0) & area_mask) if area_mask is not None else (legal != 0)
        if area_mask is not None:
            stat_max = float(np.max(suit[legal_ok])) * 100.0 if np.any(legal_ok) else 0.0
            stat_mean = float(np.mean(suit[area_mask])) * 100.0
            stat_st = float(np.mean(res["soil_temp_c"][area_mask]))
            stat_sm = float(np.mean(res["soil_moisture"][area_mask]))
        else:
            stat_max = float(np.max(suit[legal_ok])) * 100.0 if np.any(legal_ok) else 0.0
            stat_mean = float(np.mean(suit)) * 100.0
            stat_st = float(np.mean(res["soil_temp_c"]))
            stat_sm = float(np.mean(res["soil_moisture"]))

        return {
            "pilot_name": self.cfg.name,
            "bbox": {
                "min_lon": self.cfg.bbox_wgs84.min_lon,
                "max_lon": self.cfg.bbox_wgs84.max_lon,
                "min_lat": self.cfg.bbox_wgs84.min_lat,
                "max_lat": self.cfg.bbox_wgs84.max_lat,
            },
            "species": species,
            "species_name": self.profiles[species]["scientific_name"],
            "date": target_date,
            "weather_source": weather.source,
            "weather_source_label": _public_weather_source_label(weather.source),
            "weather_mode": _classify_weather_mode(weather.source),
            "mean_precip_25d_mm": round(float(np.sum(weather.precip_mm[-25:])), 1),
            "stats": {
                "max_suitability_pct": int(round(stat_max)),
                "mean_suitability_pct": int(round(stat_mean)),
                "optimal_harvestable_ha": round(float(np.sum(harvestable_high)) * pixel_ha, 1),
                "mean_soil_temp_c": round(stat_st, 1),
                "mean_soil_moisture": round(stat_sm, 2),
            },
            "top_sectors": sectors[:5],
            **({"closed_day": self.closed_day(target_date)} if self._weekday_refs() else {}),
        }

    def get_zones_geojson(self) -> Dict[str, Any]:
        """Return GeoJSON FeatureCollection of active and planned Madrid study zones."""
        b = self.cfg.bbox_wgs84

        def _rect_coords(min_lon: float, min_lat: float, max_lon: float, max_lat: float):
            return [[
                [min_lon, min_lat],
                [max_lon, min_lat],
                [max_lon, max_lat],
                [min_lon, max_lat],
                [min_lon, min_lat],
            ]]

        features = [
            {
                "type": "Feature",
                "properties": {
                    "id": "guadarrama_lozoya",
                    "name": self.cfg.name,
                    "status": "active",
                    "resolution_m": self.cfg.resolution_m,
                    "description": "Zona piloto activa con relieve 3D, radiación solar, TWI y downscaling microclimático.",
                    "center_lon": round(0.5 * (b.min_lon + b.max_lon), 5),
                    "center_lat": round(0.5 * (b.min_lat + b.max_lat), 5),
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(b.min_lon, b.min_lat, b.max_lon, b.max_lat),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "alto_guadarrama",
                    "name": "Alto Guadarrama (Navacerrada - Fuenfría)",
                    "status": "planned",
                    "description": "Próxima expansión: pinares montanos y vertiente sur de Siete Picos.",
                    "center_lon": -4.03,
                    "center_lat": 40.775,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-4.12, 40.73, -3.94, 40.82),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "sierra_rincon",
                    "name": "Sierra del Rincón (Montejo - Puebla)",
                    "status": "planned",
                    "description": "Próxima expansión: hayedos, rebollares y castañares húmedos (B. reticulatus / edulis).",
                    "center_lon": -3.48,
                    "center_lat": 41.06,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-3.58, 40.99, -3.38, 41.13),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "sierra_oeste",
                    "name": "Sierra Oeste (Cenicientos - Cadalso)",
                    "status": "planned",
                    "description": "Próxima expansión: encinares, castañares y jarales silíceos (B. aereus).",
                    "center_lon": -4.375,
                    "center_lat": 40.30,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-4.50, 40.23, -4.25, 40.37),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "soria_pinar_grande",
                    "name": "Pinar Grande - Montes de Soria",
                    "status": "active",
                    "description": "Parque Micológico Montes de Soria (PMSO-50.001): pinares silvestres de referencia (B. edulis / B. pinophilus).",
                    "center_lon": -2.88,
                    "center_lat": 41.825,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-3.02, 41.74, -2.74, 41.90),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "soria_urbion",
                    "name": "Pinares de Urbión (Vinuesa - Covaleda)",
                    "status": "active",
                    "description": "Coto Micológico Pinares de Urbión: pinares montanos y cabecera del Duero (B. pinophilus / B. edulis).",
                    "center_lon": -2.82,
                    "center_lat": 41.98,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-2.96, 41.905, -2.68, 42.06),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "segovia_montes",
                    "name": "Montes de Segovia y Valsaín",
                    "status": "active",
                    "description": "Vertiente norte de Guadarrama: pinares de Valsaín (OAPN) y Montes de Segovia (Micocyl).",
                    "center_lon": -4.08,
                    "center_lat": 40.89,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-4.22, 40.825, -3.945, 40.96),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "avila_gredos",
                    "name": "Sierra de Gredos - El Tiemblo (Ávila)",
                    "status": "active",
                    "description": "Acotados de Gredos (Micocyl), El Tiemblo y Casillas: castañares, rebollares y pinares. Valle de Iruelas, cerrado por incendio.",
                    "center_lon": -4.68,
                    "center_lat": 40.365,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-4.85, 40.28, -4.51, 40.45),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "cantalojas_galve",
                    "name": "Cantalojas - Galve de Sorbe (Guadalajara)",
                    "status": "active",
                    "description": "Pinares de pino silvestre y rebollares de la Sierra de Ayllón (Guadalajara). Incendio julio 2026 bloqueado.",
                    "center_lon": -3.175,
                    "center_lat": 41.205,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-3.30, 41.14, -3.05, 41.27),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "burgos_pinares",
                    "name": "Pinares de Burgos (Quintanar - Neila)",
                    "status": "active",
                    "description": "Comarca de Pinares de Burgos: Quintanar de la Sierra, Canicosa, Regumiel, Vilviestre y Neila.",
                    "center_lon": -3.065,
                    "center_lat": 42.01,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-3.17, 41.90, -2.96, 42.12),
                },
            },
            {
                "type": "Feature",
                "properties": {
                    "id": "rioja_cameros",
                    "name": "Sierra de Cameros (Cebollera, La Rioja)",
                    "status": "active",
                    "description": "Pinares y hayedos de Villoslada, Lumbreras, Ortigosa, El Rasillo, Nieva y Viniegra de Arriba. Cerrado lunes y martes salvo festivos.",
                    "center_lon": -2.69,
                    "center_lat": 42.12,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": _rect_coords(-2.87, 41.993, -2.51, 42.258),
                },
            },
        ]
        return {"type": "FeatureCollection", "features": features}

    @staticmethod
    def _rdp_simplify(pts: np.ndarray, eps: float) -> np.ndarray:
        """Simplify a 2D polyline using Ramer-Douglas-Peucker in pixel coordinates."""
        if len(pts) < 3:
            return pts
        start, end = pts[0], pts[-1]
        vec = end - start
        norm = float(np.hypot(vec[0], vec[1]))
        if norm < 1e-12:
            dists = np.hypot(pts[:, 0] - start[0], pts[:, 1] - start[1])
        else:
            dists = np.abs(vec[0] * (start[1] - pts[:, 1]) - (start[0] - pts[:, 0]) * vec[1]) / norm
        idx = int(np.argmax(dists))
        if float(dists[idx]) > eps:
            left = BoletusEngine._rdp_simplify(pts[: idx + 1], eps)
            right = BoletusEngine._rdp_simplify(pts[idx:], eps)
            return np.vstack([left[:-1], right])
        return np.vstack([start, end])

    @staticmethod
    def _contour_generator(xs: np.ndarray, ys: np.ndarray, z: np.ndarray):
        """Return a contour line callable compatible with matplotlib 3.8+ (contourpy) and older matplotlib."""
        try:
            import contourpy

            cg = contourpy.contour_generator(xs, ys, z, corner_mask=True)
            return lambda level: cg.lines(float(level))
        except ImportError:
            from matplotlib._contour import QuadContourGenerator

            qcg = QuadContourGenerator(xs, ys, z, None, True, 0)

            def _lines(level: float):
                raw = qcg.create_contour(float(level))
                if isinstance(raw, tuple) and len(raw) == 2 and isinstance(raw[0], list):
                    return raw[0]
                return raw

            return _lines

    def _mask_to_geojson_geometry(
        self,
        mask: np.ndarray,
        min_area_px: float = 40.0,
        rdp_eps: float = 1.0,
        erode: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Extract smooth, simplified WGS84 Polygon/MultiPolygon GeoJSON geometry from a boolean raster mask."""
        if not np.any(mask):
            return None

        from matplotlib.path import Path as MplPath

        m = np.pad(mask.astype(bool), 1, mode="constant", constant_values=False)
        if erode:
            m = binary_opening(m, structure=np.ones((3, 3), dtype=bool))
            m = binary_closing(m, structure=np.ones((5, 5), dtype=bool))
            sigma = 0.85
        else:
            m = binary_closing(m, structure=np.ones((3, 3), dtype=bool))
            sigma = 0.65
        if not np.any(m):
            return None

        z = gaussian_filter(m.astype(np.float64), sigma=sigma, mode="constant", cval=0.0)
        h, w = z.shape
        xs, ys = np.meshgrid(
            np.arange(w, dtype=np.float64) - 1.0,
            np.arange(h, dtype=np.float64) - 1.0,
        )
        get_lines = self._contour_generator(xs, ys, z)
        raw_contours = get_lines(0.5)

        rings_px: List[Tuple[float, np.ndarray]] = []
        for item in raw_contours:
            if not (isinstance(item, np.ndarray) and item.ndim == 2 and item.shape[0] >= 4 and item.shape[1] == 2):
                continue
            x_px, y_px = item[:, 0], item[:, 1]
            area = 0.5 * float(np.abs(np.sum(x_px[:-1] * y_px[1:] - x_px[1:] * y_px[:-1])))
            if area < min_area_px:
                continue
            simp = self._rdp_simplify(item, rdp_eps)
            if len(simp) < 4:
                continue
            if not np.allclose(simp[0], simp[-1]):
                simp = np.vstack([simp, simp[0]])
            simp[:, 0] = np.clip(simp[:, 0], 0.0, float(self.grid.width - 1))
            simp[:, 1] = np.clip(simp[:, 1], 0.0, float(self.grid.height - 1))
            rings_px.append((area, simp))

        if not rings_px:
            return None

        rings_px.sort(key=lambda t: t[0], reverse=True)
        paths = [MplPath(r) for _, r in rings_px]
        parent_idx: List[Optional[int]] = [None] * len(rings_px)
        depth: List[int] = [0] * len(rings_px)

        for i in range(len(rings_px)):
            test_pt = rings_px[i][1][0]
            containing = []
            for j in range(i):
                if paths[j].contains_point(test_pt):
                    containing.append(j)
            depth[i] = len(containing)
            if containing:
                parent_idx[i] = containing[-1]

        def _ring_to_lonlat(ring_px: np.ndarray, ccw: bool) -> List[List[float]]:
            ux, uy = self.grid.rowcol_to_xy(ring_px[:, 1], ring_px[:, 0])
            lon_arr, lat_arr = utm30n_to_wgs84(ux, uy)
            coords = [[round(float(lo), 5), round(float(la), 5)] for lo, la in zip(lon_arr, lat_arr)]
            if coords[0] != coords[-1]:
                coords.append(coords[0])
            signed_area = sum(
                coords[k][0] * coords[k + 1][1] - coords[k + 1][0] * coords[k][1]
                for k in range(len(coords) - 1)
            )
            if (ccw and signed_area < 0) or ((not ccw) and signed_area > 0):
                coords.reverse()
            return coords

        polygons: List[List[List[List[float]]]] = []
        outer_map: Dict[int, int] = {}
        for i, (_, ring) in enumerate(rings_px):
            if depth[i] % 2 == 0:
                outer_map[i] = len(polygons)
                polygons.append([_ring_to_lonlat(ring, ccw=True)])
            else:
                p_idx = parent_idx[i]
                if p_idx is not None and p_idx in outer_map:
                    polygons[outer_map[p_idx]].append(_ring_to_lonlat(ring, ccw=False))

        if not polygons:
            return None
        if len(polygons) == 1:
            return {"type": "Polygon", "coordinates": polygons[0]}
        return {"type": "MultiPolygon", "coordinates": polygons}

    def _add_official_contours(self, lz: np.ndarray, add: Any) -> None:
        """One contour per authority, plus the prohibited areas, from the official legal layer."""
        refs = load_legal_refs()
        code = np.rint(self.static["legal_ref"]).astype(np.int32)
        only_autumn = self.static["legal_autumn"] > 0.5
        groups: "OrderedDict[Tuple[str, str], Tuple[str, List[int]]]" = OrderedDict()
        for v in np.unique(code):
            ref = refs.get(str(int(v)))
            if ref is None or v == REF_UNLISTED or ref.get("no_contour") or np.all(lz[code == v] == 2):  # general rules draw no contour
                continue
            owner = ref["municipality"]
            if v > REF_PUBLIC_FOREST:
                key = (f"Monte público de {owner} (consultar)", "coto")
            elif np.all(lz[code == v] == 0):
                key = (f"{owner} (No recolectar)" if ref["label"].startswith("No recolectar") else f"{owner} (Prohibido)", "prohibited")
            else:
                key = (f"Coto {owner}", "coto")
            groups.setdefault(key, (ref["permit_url"], []))[1].append(int(v))
        for (name, kind), (url, codes) in groups.items():
            mask = np.isin(code, codes)
            if kind == "prohibited":
                add(name=name, short_name=name, kind=kind, permit_url=url, mask=mask, autumn_only=False)
                continue
            for sub, suffix, is_aut in (
                (mask & ~only_autumn, "", False),
                (mask & only_autumn, " (solo en otoño)", True),
            ):
                if np.any(sub):
                    add(
                        name=name + suffix,
                        short_name=name + suffix,
                        kind=kind,
                        permit_url=url,
                        mask=sub,
                        autumn_only=is_aut,
                    )

    def _mask_label_lonlat(self, mask: np.ndarray) -> Optional[Tuple[float, float]]:
        """Find a clean interior label coordinate (pole of inaccessibility of largest component)."""
        if not np.any(mask):
            return None
        labeled, n_comp = nd_label(mask)
        if n_comp <= 0:
            return None
        counts = np.bincount(labeled.ravel())
        counts[0] = 0
        largest_id = int(np.argmax(counts))
        comp = labeled == largest_id
        dist = distance_transform_edt(comp)
        r_idx, c_idx = np.unravel_index(int(np.argmax(dist)), dist.shape)
        ux, uy = self.grid.rowcol_to_xy(np.array([float(r_idx)]), np.array([float(c_idx)]))
        lon, lat = utm30n_to_wgs84(ux[0], uy[0])
        return round(float(lon), 5), round(float(lat), 5)

    def _weekday_refs(self) -> Dict[int, Dict[str, Any]]:
        """The permits of this comarca that close some days of the week: none outside La Rioja."""
        if self._weekday_refs_cache is None:
            here = np.unique(np.rint(self.static["legal_ref"]).astype(np.int32)) if "legal_ref" in self.static else []
            refs = load_legal_refs()
            self._weekday_refs_cache = {int(k): refs[str(int(k))] for k in here if refs.get(str(int(k)), {}).get("closed_weekdays")}
        return self._weekday_refs_cache

    def closed_day(self, date_iso: str) -> Optional[Dict[str, Any]]:
        """Why nobody may gather here that day of the week and when one may again, or None."""
        ref = next((r for r in self._weekday_refs().values() if closed_days.closes(r, date_iso)), None)
        if ref is None:
            return None
        opens = closed_days.next_open(ref, date_iso)
        return {
            "date": str(date_iso)[:10],
            "day_text": closed_days.day_words(date_iso),
            "rule": closed_days.rule_words(ref),
            "text": f"El {closed_days.day_words(date_iso)} no se puede. {closed_days.rule_words(ref)}.",
            "next_open": opens,
            "next_open_text": closed_days.day_words(opens),
            "url": str(ref.get("closed_source") or ref.get("permit_url") or ""),
        }

    def legal_grid(self, date_iso: str, weekly: bool = True) -> np.ndarray:
        """Legal class per pixel on a date: autumn-only pixels are prohibited the rest of the year.

        With `weekly=False`, as if the rule about the days of the week did not exist: for curves, months and permits.
        """
        legal = np.rint(self.static["legal_zone"]).astype(np.int16)
        only_autumn = self.static.get("legal_autumn")
        if only_autumn is not None and not is_autumn(date_iso):
            legal[only_autumn > 0.5] = 0
        closed = [code for code, ref in self._weekday_refs().items() if closed_days.closes(ref, date_iso)] if weekly else []
        if closed:
            legal[np.isin(np.rint(self.static["legal_ref"]).astype(np.int32), closed)] = 0
        return legal

    def _tree_label(self, r: int, c: int, host_id: int) -> str:
        """Host label; pines other than Scots pine share its class in the model but keep their own name."""
        if "tree_species" in self.static:
            name = _TREE_NAMES_ES.get(int(self.static["tree_species"][r, c]))
            if name:
                return name
        return HOST_LABELS_ES.get(host_id, "Desconocido")

    def _open_habitat_label(self, open_hab_id: int) -> str:
        """Human-readable Spanish label for grassland / Eryngium open-habitat classes (0..4)."""
        try:
            from ..geo import pilot_data as _pd

            labels = getattr(_pd, "OPEN_HABITAT_LABELS_ES", None)
            if isinstance(labels, Mapping) and open_hab_id in labels:
                return str(labels[open_hab_id])
        except Exception:
            pass
        return _OPEN_HABITAT_FALLBACK_LABELS_ES.get(int(open_hab_id), "Desconocido")

    def fire_info(self, r: int, c: int) -> Optional[Dict[str, Any]]:
        """Recent wildfire at a pixel (see scripts/build_fire_layers.py), or None."""
        year = int(self.static["fire_year"][r, c]) if "fire_year" in self.static else 0
        if not year:
            return None
        severe = float(self.static["fire_dnbr"][r, c]) >= 0.27
        return {
            "year": year,
            "severe": severe,
            "label": f"Zona quemada en {year}" + ("" if severe else " (daño leve o parcial)"),
            "note": "No entres a recolectar: puede haber caída de árboles y trabajos con maquinaria. "
                    "Los boletos dependen de árboles vivos, así que aquí no se estima potencial.",
        }

    def legal_info(self, r: int, c: int, date_iso: str, weekly: bool = True) -> Dict[str, Any]:
        """Legal status of a pixel on a date, with the authority that issues the permit there."""
        base_id = int(np.rint(self.static["legal_zone"][r, c]))
        legal_id = int(self.legal_grid(date_iso, weekly)[r, c])
        zone_id = getattr(self.cfg, "zone_id", "guadarrama_lozoya")
        code = int(np.rint(self.static["legal_ref"][r, c])) if "legal_ref" in self.static else 0
        ref = load_legal_refs().get(str(code))
        info: Dict[str, Any] = {
            "zone_id": legal_id,
            "label": LEGAL_LABELS_ES.get(legal_id, "Desconocido"),
            "harvest_allowed": legal_id != 0,
        }
        if ref is None:
            x, y = self.grid.rowcol_to_xy(np.array([r]), np.array([c]))
            lon, lat = utm30n_to_wgs84(x[0], y[0])
            info.update(_resolve_permit_info(zone_id, float(lon), float(lat), legal_id))
            return info
        info.update(ref)
        info.pop("permit_day_url", None)
        if legal_id == 1:
            from ..recolector.dates import today_madrid  # the assistant imports this module

            info.update(permit_link(ref, date_iso, today_madrid()))
            plan = permit_plan(ref, date_iso, today_madrid())
            if plan and not plan["past"]:
                info["permit_plan"] = plan
        if code in (REF_UNVERIFIED_BAN, REF_UNLISTED) and zone_id in _LEGAL_HELP_URLS:
            info["permit_url"] = _LEGAL_HELP_URLS[zone_id]
        if base_id == 1 and self.static["legal_autumn"][r, c] > 0.5:
            info["autumn_only"] = True
            info["permit_note"] = f"Solo en otoño: Uso Restringido B del Parque Nacional. {ref['permit_note']}"
            if legal_id == 0:
                info["label"] = "Prohibido en esta fecha — aquí solo se permite recolectar en otoño, con permiso"
        elif base_id != 0 and legal_id == 0 and closed_days.closes(ref, date_iso):
            opens = closed_days.next_open(ref, date_iso)
            info["closed_day"] = True
            info["next_open"] = opens
            info["label"] = f"Ese día no se puede — {closed_days.rule_words(ref)[0].lower()}{closed_days.rule_words(ref)[1:]}"
            info["permit_note"] = f"Puedes ir desde el {closed_days.day_words(opens)}. {ref['label'].split('. Permiso requerido')[0]}. {ref['permit_note']}"
        return info

    def get_cotos_geojson(self) -> Dict[str, Any]:
        """Return GeoJSON FeatureCollection of regulated coto and prohibited reserve contours."""
        if self._cotos_geojson_cache is not None:
            return self._cotos_geojson_cache

        zone_id = getattr(self.cfg, "zone_id", "guadarrama_lozoya")
        lz = np.rint(self.static["legal_zone"]).astype(np.int16)
        features: List[Dict[str, Any]] = []

        def _add_feature(
            name: str,
            short_name: str,
            kind: str,
            permit_url: str,
            mask: np.ndarray,
            autumn_only: bool = False,
            permit_info: Optional[str] = None,
        ) -> None:
            if kind == "prohibited" or autumn_only:
                geom = self._mask_to_geojson_geometry(mask, min_area_px=6.0, rdp_eps=0.8, erode=False)
            elif kind == "burned":
                geom = self._mask_to_geojson_geometry(mask, min_area_px=20.0, rdp_eps=1.2, erode=False)
            else:
                geom = self._mask_to_geojson_geometry(mask)
            if geom is None:
                return
            label_pt = self._mask_label_lonlat(mask)
            area_ha = round(float(np.count_nonzero(mask)) * (self.grid.resolution_m ** 2) / 1e4, 1)
            props: Dict[str, Any] = {
                "name": name,
                "short_name": short_name,
                "kind": kind,
                "autumn_only": bool(autumn_only),
                "area_ha": area_ha,
                "zone_id": zone_id,
                "permit_url": permit_url,
            }
            if permit_info:
                props["permit_info"] = permit_info
            if label_pt is not None:
                props["label_lon"] = label_pt[0]
                props["label_lat"] = label_pt[1]
            features.append({
                "type": "Feature",
                "properties": props,
                "geometry": geom,
            })

        def _add_burned_feature() -> None:
            fire_arr = self.static.get("fire_year")
            if fire_arr is None:
                return
            fire_mask = fire_arr > 0
            if not np.any(fire_mask):
                return
            years = sorted({int(y) for y in np.unique(fire_arr[fire_mask]) if int(y) > 0})
            if not years:
                return
            yr_label = f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0])
            _add_feature(
                name=f"Zona quemada (incendios {yr_label})",
                short_name=f"Zona quemada ({yr_label})",
                kind="burned",
                permit_url="",
                mask=fire_mask,
                autumn_only=False,
                permit_info=(
                    f"Superficie forestal afectada por incendios recientes ({yr_label}). "
                    "Potencial micológico anulado por seguridad y pérdida de micorrizas."
                ),
            )

        if "legal_ref" in self.static:
            self._add_official_contours(lz, _add_feature)
            _add_burned_feature()
            self._cotos_geojson_cache = {"type": "FeatureCollection", "features": features}
            return self._cotos_geojson_cache

        # Prohibited reserves (legal_zone == 0)
        prohibited_mask = lz == 0
        if np.any(prohibited_mask):
            if zone_id == "sierra_rincon":
                _add_feature(
                    name="Hayedo de Montejo (Prohibido)",
                    short_name="Hayedo de Montejo (Prohibido)",
                    kind="prohibited",
                    permit_url="https://www.sierradelrincon.org",
                    mask=prohibited_mask,
                )
            elif zone_id == "soria_urbion":
                _add_feature(
                    name="Circo de la Laguna Negra y Cumbres de Urbión (Prohibido)",
                    short_name="Laguna Negra / Urbión (Prohibido)",
                    kind="prohibited",
                    permit_url="https://pinaresdeurbion.es",
                    mask=prohibited_mask,
                )
            elif zone_id == "avila_gredos":
                _add_feature(
                    name="Cumbres Protegidas Sierra de Gredos (Prohibido)",
                    short_name="Cumbres Gredos (Prohibido)",
                    kind="prohibited",
                    permit_url="https://www.micocyl.es",
                    mask=prohibited_mask,
                )
            else:
                _add_feature(
                    name="Parque Nacional Sierra de Guadarrama (Prohibido)",
                    short_name="P.N. Guadarrama (Prohibido)",
                    kind="prohibited",
                    permit_url="https://www.parquenacionalsierraguadarrama.es",
                    mask=prohibited_mask,
                )

        # Regulated cotos (legal_zone == 1)
        coto_mask = lz == 1
        if np.any(coto_mask):
            if zone_id == "guadarrama_lozoya":
                x_grid, y_grid = self.grid.meshgrid_xy()
                lon_grid, lat_grid = utm30n_to_wgs84(x_grid, y_grid)
                m_miraflores = coto_mask & (lat_grid < 40.85)
                m_canencia = coto_mask & (~m_miraflores) & (lon_grid >= -3.80) & (lat_grid < 40.91)
                m_lozoya = coto_mask & (~m_miraflores) & (~m_canencia) & (lon_grid >= -3.82) & (lat_grid >= 40.91)
                m_rascafria = coto_mask & (~m_miraflores) & (~m_canencia) & (~m_lozoya)

                _add_feature(
                    name="Coto Miraflores de la Sierra",
                    short_name="Coto Miraflores",
                    kind="coto",
                    permit_url="https://www.mirafloresdelasierra.es",
                    mask=m_miraflores,
                )
                _add_feature(
                    name="Coto Canencia",
                    short_name="Coto Canencia",
                    kind="coto",
                    permit_url="https://canencia.sedelectronica.es/",
                    mask=m_canencia,
                )
                _add_feature(
                    name="Coto Lozoya",
                    short_name="Coto Lozoya",
                    kind="coto",
                    permit_url="https://www.lozoya.es",
                    mask=m_lozoya,
                )
                _add_feature(
                    name="Coto Rascafría",
                    short_name="Coto Rascafría",
                    kind="coto",
                    permit_url="https://www.rascafria.org/informacion-micologica/",
                    mask=m_rascafria,
                )
            elif zone_id == "alto_guadarrama":
                _add_feature(
                    name="Cotos Alto Guadarrama (Cercedilla / Navacerrada)",
                    short_name="Cotos Alto Guadarrama",
                    kind="coto",
                    permit_url="https://setaspedrizasanblas.es",
                    mask=coto_mask,
                )
            elif zone_id == "sierra_rincon":
                _add_feature(
                    name="Cotos Reserva Sierra del Rincón",
                    short_name="Cotos Sierra del Rincón",
                    kind="coto",
                    permit_url="https://www.sierradelrincon.org",
                    mask=coto_mask,
                )
            elif zone_id == "sierra_oeste":
                _add_feature(
                    name="Coto Castañar de Rozas de Puerto Real",
                    short_name="Coto Rozas de Pto. Real",
                    kind="coto",
                    permit_url="https://www.comunidad.madrid/servicios/medio-rural/aprovechamientos-forestales",
                    mask=coto_mask,
                )
            elif zone_id == "soria_pinar_grande":
                _add_feature(
                    name="Parque Micológico Montes de Soria (PMSO-50.001)",
                    short_name="Montes de Soria",
                    kind="coto",
                    permit_url="https://permisos.micologiacyl.es",
                    mask=coto_mask,
                )
            elif zone_id == "soria_urbion":
                _add_feature(
                    name="Coto Micológico Pinares de Urbión",
                    short_name="Pinares de Urbión",
                    kind="coto",
                    permit_url="https://pinaresdeurbion.es",
                    mask=coto_mask,
                )
            elif zone_id == "segovia_montes":
                _add_feature(
                    name="Montes de Segovia (Micocyl) / Valsaín (OAPN)",
                    short_name="Montes de Segovia / Valsaín",
                    kind="coto",
                    permit_url="https://www.micocyl.es",
                    mask=coto_mask,
                )
            elif zone_id == "avila_gredos":
                _add_feature(
                    name="Acotado Micocyl Ávila – Gredos / El Tiemblo",
                    short_name="Micocyl Ávila – Gredos",
                    kind="coto",
                    permit_url="https://www.micocyl.es",
                    mask=coto_mask,
                )
            else:
                _add_feature(
                    name=f"Coto Regulado ({self.cfg.name})",
                    short_name=f"Coto {self.cfg.name}",
                    kind="coto",
                    permit_url="",
                    mask=coto_mask,
                )

        self._cotos_geojson_cache = {"type": "FeatureCollection", "features": features}
        return self._cotos_geojson_cache

    def get_contours_geojson(self, step_m: int = 100) -> Dict[str, Any]:
        """Extract real elevation contour lines (IGN MDT05) and 200 m elevation labels as GeoJSON."""
        step_m = normalize_contour_step_m(step_m)
        with self._cache_lock:
            cached = self._contours_geojson_cache.get(step_m)
        if cached is not None:
            return cached

        zone_id = getattr(self.cfg, "zone_id", "guadarrama_lozoya")
        elev_raw = self.static.get("elevation", self.static["dem"]).astype(np.float64)
        elev = gaussian_filter(elev_raw, sigma=1.1, mode="nearest")
        h, w = elev.shape
        xs, ys = np.meshgrid(
            np.arange(w, dtype=np.float64),
            np.arange(h, dtype=np.float64),
        )
        get_lines = self._contour_generator(xs, ys, elev)

        min_e = int(np.ceil(float(np.nanmin(elev)) / step_m) * step_m)
        max_e = int(np.floor(float(np.nanmax(elev)) / step_m) * step_m)
        major_step = step_m * 2

        features: List[Dict[str, Any]] = []
        placed_labels: List[Tuple[float, float]] = []

        for elev_m in range(min_e, max_e + 1, step_m):
            is_major = (elev_m % major_step == 0)
            raw_contours = get_lines(float(elev_m))

            min_len = 8.0 if is_major else 12.0
            rdp_eps = 1.15 if is_major else 1.45

            for seg in raw_contours:
                if not (isinstance(seg, np.ndarray) and seg.ndim == 2 and seg.shape[0] >= 4 and seg.shape[1] == 2):
                    continue
                diffs = np.diff(seg, axis=0)
                seg_lens = np.hypot(diffs[:, 0], diffs[:, 1])
                total_len = float(np.sum(seg_lens))
                if total_len < min_len:
                    continue

                simp = self._rdp_simplify(seg, rdp_eps)
                if len(simp) < 2:
                    continue
                simp[:, 0] = np.clip(simp[:, 0], 0.0, float(w - 1))
                simp[:, 1] = np.clip(simp[:, 1], 0.0, float(h - 1))

                ux, uy = self.grid.rowcol_to_xy(simp[:, 1], simp[:, 0])
                lon_arr, lat_arr = utm30n_to_wgs84(ux, uy)
                coords = [[round(float(lo), 5), round(float(la), 5)] for lo, la in zip(lon_arr, lat_arr)]
                if len(coords) < 2:
                    continue

                features.append({
                    "type": "Feature",
                    "properties": {
                        "elev_m": int(elev_m),
                        "major": bool(is_major),
                        "zone_id": zone_id,
                    },
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coords,
                    },
                })

                # Add elevation label Point features on long major contours (every 200 m)
                if is_major and total_len >= 40.0:
                    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
                    fracs = [0.5] if total_len < 160.0 else [0.28, 0.72]
                    for frac in fracs:
                        target_d = frac * total_len
                        idx = int(np.searchsorted(cum, target_d))
                        idx = min(max(idx, 0), len(seg) - 1)
                        px = float(np.clip(seg[idx, 0], 0.0, float(w - 1)))
                        py = float(np.clip(seg[idx, 1], 0.0, float(h - 1)))
                        if px < 10.0 or px > (w - 11.0) or py < 10.0 or py > (h - 11.0):
                            continue
                        too_close = any((px - ox) ** 2 + (py - oy) ** 2 < (28.0 ** 2) for ox, oy in placed_labels)
                        if too_close:
                            continue
                        placed_labels.append((px, py))
                        lux, luy = self.grid.rowcol_to_xy(np.array([py]), np.array([px]))
                        llo, lla = utm30n_to_wgs84(lux[0], luy[0])
                        features.append({
                            "type": "Feature",
                            "properties": {
                                "kind": "label",
                                "elev_m": int(elev_m),
                                "major": True,
                                "zone_id": zone_id,
                                "label": f"{int(elev_m)} m",
                            },
                            "geometry": {
                                "type": "Point",
                                "coordinates": [round(float(llo), 5), round(float(lla), 5)],
                            },
                        })

        fc = {"type": "FeatureCollection", "features": features}
        with self._cache_lock:
            self._contours_geojson_cache[step_m] = fc
        return fc

    def _tile_overlap_mask(
        self, z: int, x: int, y: int, pad_deg: float = 0.0
    ) -> Tuple[bool, Optional[np.ndarray], Optional[np.ndarray]]:
        min_lon, min_lat, max_lon, max_lat = tile_bounds_wgs84(z, x, y)
        b = self.cfg.bbox_wgs84
        if (
            max_lon < b.min_lon - pad_deg
            or min_lon > b.max_lon + pad_deg
            or max_lat < b.min_lat - pad_deg
            or min_lat > b.max_lat + pad_deg
        ):
            return False, None, None
        lon_g, lat_g = tile_pixel_lonlat(z, x, y, size=256)
        ux, uy = wgs84_to_utm30n(lon_g, lat_g)
        row_g, col_g = self.grid.xy_to_rowcol(ux, uy)
        return True, row_g, col_g

    def _zone_terrain_contrib(self, z: int, x: int, y: int, base_elev: float = 400.0) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """Compute raised-cosine tapered weight and relative elevation for one zone tile (C1 smooth)."""
        overlaps, row_g, col_g = self._tile_overlap_mask(z, x, y, pad_deg=0.075)
        if not overlaps:
            return None
        h, w = self.static["dem"].shape
        row_c = np.clip(row_g, 0.0, h - 1.0)
        col_c = np.clip(col_g, 0.0, w - 1.0)
        edge_elev = sample_bilinear(self.static["dem"], row_c, col_c, fill=base_elev)

        dr_out = np.maximum(0.0, np.maximum(-row_g, row_g - (h - 1.0)))
        dc_out = np.maximum(0.0, np.maximum(-col_g, col_g - (w - 1.0)))
        dist_m = np.hypot(dr_out, dc_out) * self.grid.resolution_m
        taper_radius_m = 3500.0
        u = np.clip(dist_m / taper_radius_m, 0.0, 1.0)
        taper = np.where(dist_m >= taper_radius_m, 0.0, 0.5 * (1.0 + np.cos(np.pi * u)))
        return taper, edge_elev

    def render_terrain_rgb_tile(self, z: int, x: int, y: int) -> bytes:
        """Render a 256x256 Mapbox Terrain-RGB PNG tile with C1 smooth regional tapering."""
        tkey = (z, x, y)
        def draw() -> bytes:
            base_elev = 400.0
            contrib = self._zone_terrain_contrib(z, x, y, base_elev=base_elev)
            if contrib is None:
                elev = np.full((256, 256), base_elev, dtype=np.float64)
            else:
                taper, edge_elev = contrib
                elev = base_elev + (edge_elev - base_elev) * taper

            # Terrain-RGB encoding: height = -10000 + ((R*256*256 + G*256 + B) * 0.1)
            encoded = np.clip(np.rint((elev + 10000.0) * 10.0), 0, 16777215).astype(np.uint32)
            r = ((encoded >> 16) & 0xFF).astype(np.uint8)
            g = ((encoded >> 8) & 0xFF).astype(np.uint8)
            b = (encoded & 0xFF).astype(np.uint8)
            return self._encode_png(np.stack([r, g, b], axis=-1), "RGB")

        return self._terrain_tile_cache.get_or_make(tkey, draw)

    def _render_layer_rgba(
        self,
        layer: str,
        z: int,
        x: int,
        y: int,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        hour_solar: float = 13.0,
        use_live_weather: bool = False,
        hide_prohibited: bool = True,
        base_date: Optional[str] = None,
    ) -> Optional[np.ndarray]:
        """Render 256x256 RGBA array for one tile, or None if outside zone bounds."""
        overlaps, row_g, col_g = self._tile_overlap_mask(z, x, y)
        if not overlaps:
            return None

        res = self.evaluate(species, target_date, scenario, use_live_weather, base_date=base_date)

        if layer == "suitability":
            lz_grid = self.legal_grid(target_date)
            src = np.where(lz_grid == 0, 0.0, res["final_suitability"])
            # Only blend mild dilation at very distant overview zooms (z <= 8, >450m/px)
            # so zooming in/out across z9..z13 never causes sudden color pop-in/out.
            if z <= 8:
                pool_sz = 3 if z == 8 else 5
                dilated = maximum_filter(src, size=pool_sz)
                src = np.where(lz_grid == 0, 0.0, 0.35 * dilated + 0.65 * src)
            vals = sample_bilinear(src, row_g, col_g, fill=np.nan)
            rgba = _colorize_lut(np.nan_to_num(vals, nan=0.0), _SUITABILITY_STOPS)
            # Hard-zero exact prohibited pixels so zero probability color ever bleeds into forbidden zones
            r_idx = np.clip(np.rint(row_g).astype(np.int64), 0, self.grid.height - 1)
            c_idx = np.clip(np.rint(col_g).astype(np.int64), 0, self.grid.width - 1)
            inside = (row_g >= 0) & (row_g <= self.grid.height - 1) & (col_g >= 0) & (col_g <= self.grid.width - 1)
            prohibited_px = inside & (lz_grid[r_idx, c_idx] == 0)
            rgba[prohibited_px, :] = 0
        elif layer == "static_habitat":
            lz_grid = self.legal_grid(target_date)
            src = np.where(lz_grid == 0, 0.0, res["static_habitat"])
            if z <= 8:
                pool_sz = 3 if z == 8 else 5
                dilated = maximum_filter(src, size=pool_sz)
                src = np.where(lz_grid == 0, 0.0, 0.35 * dilated + 0.65 * src)
            vals = sample_bilinear(src, row_g, col_g, fill=np.nan)
            rgba = _colorize_lut(np.nan_to_num(vals, nan=0.0), _SUITABILITY_STOPS)
            r_idx = np.clip(np.rint(row_g).astype(np.int64), 0, self.grid.height - 1)
            c_idx = np.clip(np.rint(col_g).astype(np.int64), 0, self.grid.width - 1)
            inside = (row_g >= 0) & (row_g <= self.grid.height - 1) & (col_g >= 0) & (col_g <= self.grid.width - 1)
            prohibited_px = inside & (lz_grid[r_idx, c_idx] == 0)
            rgba[prohibited_px, :] = 0
        elif layer == "twi":
            vals = sample_bilinear(self.static["twi"], row_g, col_g, fill=np.nan)
            norm = np.clip((vals - 4.0) / 7.5, 0.0, 1.0)
            rgba = _colorize_lut(np.nan_to_num(norm, nan=0.0), _MOISTURE_STOPS)
        elif layer == "soil_moisture":
            vals = sample_bilinear(res["soil_moisture"], row_g, col_g, fill=np.nan)
            norm = np.clip((vals - 0.10) / 0.32, 0.0, 1.0)
            rgba = _colorize_lut(np.nan_to_num(norm, nan=0.0), _MOISTURE_STOPS)
        elif layer == "soil_temp":
            vals = sample_bilinear(res["soil_temp_c"], row_g, col_g, fill=np.nan)
            norm = np.clip((vals - 2.0) / 22.0, 0.0, 1.0)
            rgba = _colorize_lut(np.nan_to_num(norm, nan=0.0), _TEMP_STOPS)
        elif layer == "solar":
            vals = sample_bilinear(res["solar_active"], row_g, col_g, fill=np.nan)
            norm = np.clip((vals - 1.5) / 5.5, 0.0, 1.0)
            rgba = _colorize_lut(np.nan_to_num(norm, nan=0.0), _SOLAR_STOPS)
        elif layer == "sun_instant":
            illum, _, _ = self.get_instant_sun(target_date, hour_solar)
            vals = sample_bilinear(illum, row_g, col_g, fill=np.nan)
            rgba = np.zeros((256, 256, 4), dtype=np.uint8)
            valid = ~np.isnan(vals)
            shadow = np.clip(1.0 - vals[valid], 0.0, 1.0)
            rgba[valid, 0] = np.where(vals[valid] > 0.45, 253, 15).astype(np.uint8)
            rgba[valid, 1] = np.where(vals[valid] > 0.45, 224, 23).astype(np.uint8)
            rgba[valid, 2] = np.where(vals[valid] > 0.45, 71, 42).astype(np.uint8)
            rgba[valid, 3] = np.where(
                vals[valid] > 0.45,
                np.clip((vals[valid] - 0.45) * 180.0, 0, 120),
                np.clip(shadow * 185.0, 35, 185),
            ).astype(np.uint8)
        elif layer == "legal":
            r_idx = np.clip(np.rint(row_g).astype(np.int64), 0, self.grid.height - 1)
            c_idx = np.clip(np.rint(col_g).astype(np.int64), 0, self.grid.width - 1)
            inside = (row_g >= 0) & (row_g <= self.grid.height - 1) & (col_g >= 0) & (col_g <= self.grid.width - 1)
            lz = self.legal_grid(target_date)[r_idx, c_idx]
            rgba = np.zeros((256, 256, 4), dtype=np.uint8)
            struct = np.ones((5, 5), dtype=bool)
            yy, xx = np.mgrid[0:256, 0:256]
            for val, color in (
                (2, [34, 197, 94, 155]),
                (1, [245, 158, 11, 235]),
                (0, [239, 68, 68, 240]),
            ):
                mask = inside & (lz == val)
                if not np.any(mask):
                    continue
                # Soft fill: the official boundaries are too fragmented to read from their edges alone
                rgba[mask] = [*color[:3], 85]
                edge = mask ^ binary_erosion(mask, structure=struct, border_value=1)
                if not np.any(edge):
                    continue
                mf = mask.astype(np.int16)
                gy = np.abs(np.roll(mf, 1, axis=0) - np.roll(mf, -1, axis=0))
                gx = np.abs(np.roll(mf, 1, axis=1) - np.roll(mf, -1, axis=1))
                dash = np.where(gy >= gx, (xx % 10) < 6, (yy % 10) < 6)
                rgba[edge & dash] = color
        else:
            raise ValueError(f"Unsupported layer: {layer}")

        if layer not in ("legal", "sun_instant"):
            outside = np.isnan(vals)
            rgba[outside, 3] = 0
        return rgba

    def render_layer_tile(
        self,
        layer: str,
        z: int,
        x: int,
        y: int,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        hour_solar: float = 13.0,
        use_live_weather: bool = False,
        hide_prohibited: bool = True,
        base_date: Optional[str] = None,
    ) -> bytes:
        """Render a 256x256 RGBA PNG overlay tile for MapLibre GL JS (LRU cached)."""
        effective_base = self._resolve_effective_base_date(
            target_date,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )
        mode = self._live_mode() if use_live_weather else scenario
        lkey = (
            layer, z, x, y, species, target_date[:10], mode,
            round(float(hour_solar), 1) if layer == "sun_instant" else None,
            bool(hide_prohibited) if layer == "suitability" else False,
            effective_base,
            findings_key(self._findings_here(species)) if layer in PERSONAL_LAYERS else None,
        )
        def draw() -> bytes:
            rgba = self._render_layer_rgba(
                layer=layer, z=z, x=x, y=y, species=species,
                target_date=target_date, scenario=scenario,
                hour_solar=hour_solar, use_live_weather=use_live_weather,
                hide_prohibited=hide_prohibited,
                base_date=base_date,
            )
            if rgba is None:
                rgba = np.zeros((256, 256, 4), dtype=np.uint8)
            return self._encode_png(rgba, "RGBA")

        return self._layer_tile_cache.get_or_make(lkey, draw, keep=lambda _: not use_live_weather or mode == self._live_mode())


class _LazyZoneEngineMap(Mapping):
    """Dict-like mapping that instantiates each BoletusEngine lazily on first access.

    Keeps RAM and startup CPU proportional to the active province(s) instead of
    loading all 8 zones' numpy grids at once.
    """

    def __init__(
        self,
        specs: Dict[str, Tuple[Path, ZoneConfig]],
        findings_store: FindingsStore,
        weather_store: Optional[WeatherHistoryStore] = None,
    ):
        self._specs: Dict[str, Tuple[Path, ZoneConfig]] = dict(specs)
        self._findings_store = findings_store
        self._weather_store = weather_store
        self._loaded: Dict[str, BoletusEngine] = {}
        self._lock = threading.Lock()

    def __getitem__(self, zid: str) -> BoletusEngine:
        if zid not in self._specs:
            raise KeyError(zid)
        eng = self._loaded.get(zid)
        if eng is not None:
            return eng
        with self._lock:
            eng = self._loaded.get(zid)
            if eng is None:
                zdir, zcfg = self._specs[zid]
                eng = BoletusEngine(
                    pilot_dir=zdir,
                    cfg=zcfg,
                    findings_store=self._findings_store,
                    weather_store=self._weather_store,
                )
                self._loaded[zid] = eng
            return eng

    def __iter__(self) -> Iterator[str]:
        return iter(self._specs)

    def __len__(self) -> int:
        return len(self._specs)

    def __contains__(self, key: object) -> bool:
        return key in self._specs

    def loaded_values(self) -> List[BoletusEngine]:
        with self._lock:
            return list(self._loaded.values())

    def loaded_keys(self) -> List[str]:
        with self._lock:
            return list(self._loaded.keys())


class MultiZoneEngine:
    """Manages multiple active BoletusEngine zones with lazy province-scoped loading."""

    def __init__(
        self,
        zones_root: Optional[Path] = None,
        zones_cfg: Optional[Dict[str, ZoneConfig]] = None,
        findings_store: Optional[FindingsStore] = None,
    ):
        self.zones_cfg = zones_cfg or load_zones_config()
        self.zones_root = zones_root or (DATA_DIR / "zones")
        self.profiles = load_species_profiles()
        self.findings_store = findings_store or FindingsStore()
        zone_specs: Dict[str, Tuple[Path, ZoneConfig]] = {}

        for zid, zcfg in self.zones_cfg.items():
            zdir = self.zones_root / zid
            if not (zdir / "layers.npz").exists() and zid == "guadarrama_lozoya":
                # Fallback to legacy pilot directory
                legacy_dir = DATA_DIR / "pilot_guadarrama"
                if (legacy_dir / "layers.npz").exists():
                    zdir = legacy_dir
            if (zdir / "layers.npz").exists():
                zone_specs[zid] = (zdir, zcfg)

        if not zone_specs:
            raise RuntimeError(f"No built zones found under {self.zones_root}. Run scripts/build_pilot_layers.py --all-zones.")

        self._weather_store = WeatherHistoryStore()
        self.engines: _LazyZoneEngineMap = _LazyZoneEngineMap(
            zone_specs,
            findings_store=self.findings_store,
            weather_store=self._weather_store,
        )

        self._cache_lock = threading.Lock()
        self._terrain_tile_cache = MapCache()
        self._layer_tile_cache = MapCache()
        self._improving_cache: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
        self._cotos_by_zone: Dict[str, List[Dict[str, Any]]] = {}
        self._contours_by_zone: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}
        self.default_zone_id = "guadarrama_lozoya" if "guadarrama_lozoya" in self.engines else next(iter(self.engines))
        self.cfg = self.engines[self.default_zone_id].cfg
        self.grid = self.engines[self.default_zone_id].grid

    def _resolve_target_zone_ids(self, allowed_zones: Optional[Iterable[str]] = None) -> List[str]:
        if allowed_zones is None:
            return list(self.engines.keys())
        seen = set()
        out: List[str] = []
        for zid in allowed_zones:
            z = str(zid).strip()
            if z and z in self.engines and z not in seen:
                seen.add(z)
                out.append(z)
        return out if out else list(self.engines.keys())

    def invalidate_cache(self) -> None:
        with self._cache_lock:
            self._layer_tile_cache.clear()
            self._improving_cache.clear()
        for eng in self.engines.loaded_values():
            eng.invalidate_cache()

    def _live_mode(self) -> str:
        """As in each comarca: another key while any of them cannot read the months before."""
        return "+".join([live_edition(), *(z for z in self.engines.loaded_keys() if "sin-meses" in self.engines[z]._live_mode())])

    def get_weather_status(self) -> Dict[str, Any]:
        return self.engines[self.default_zone_id].get_weather_status()

    def get_zones_geojson(self, zone_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        allowed = {str(z).strip() for z in zone_ids if str(z).strip()} if zone_ids is not None else None
        features = []
        for zid, zcfg in self.zones_cfg.items():
            if allowed is not None and zid not in allowed:
                continue
            b = zcfg.bbox_wgs84
            is_active = zid in self.engines
            features.append({
                "type": "Feature",
                "properties": {
                    "id": zid,
                    "name": zcfg.name,
                    "short_name": zcfg.short_name,
                    "region": zcfg.region,
                    "status": "active" if is_active else "planned",
                    "resolution_m": zcfg.resolution_m,
                    "description": zcfg.description,
                    "center_lon": round(0.5 * (b.min_lon + b.max_lon), 5),
                    "center_lat": round(0.5 * (b.min_lat + b.max_lat), 5),
                    "camera": zcfg.camera,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [b.min_lon, b.min_lat],
                        [b.max_lon, b.min_lat],
                        [b.max_lon, b.max_lat],
                        [b.min_lon, b.max_lat],
                        [b.min_lon, b.min_lat],
                    ]],
                },
            })
        return {"type": "FeatureCollection", "features": features}

    def get_cotos_geojson(self, zone_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        """Aggregate regulated coto and prohibited reserve contours only for requested active zones."""
        target_ids = self._resolve_target_zone_ids(zone_ids)
        all_features: List[Dict[str, Any]] = []
        for zid in target_ids:
            feats = self._cotos_by_zone.get(zid)
            if feats is None:
                fc = self.engines[zid].get_cotos_geojson()
                feats = list(fc.get("features", []))
                self._cotos_by_zone[zid] = feats
            all_features.extend(feats)
        return {"type": "FeatureCollection", "features": all_features}

    def get_contours_geojson(self, step_m: int = 100, zone_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        """Aggregate elevation contours and labels only for requested active zones (avoids computing other provinces)."""
        step_m = normalize_contour_step_m(step_m)
        target_ids = self._resolve_target_zone_ids(zone_ids)
        all_features: List[Dict[str, Any]] = []
        for zid in target_ids:
            ckey = (step_m, zid)
            with self._cache_lock:
                feats = self._contours_by_zone.get(ckey)
            if feats is None:
                fc = self.engines[zid].get_contours_geojson(step_m=step_m)
                feats = list(fc.get("features", []))
                with self._cache_lock:
                    self._contours_by_zone[ckey] = feats
            all_features.extend(feats)
        return {"type": "FeatureCollection", "features": all_features}

    def _zones_around(self, lon: float, lat: float, zone_id: Optional[str] = None) -> Iterator[str]:
        """Comarcas where a point may be: the one on screen, then those whose box holds it or, failing that, the nearest.

        The boxes come from the configuration, so the other comarcas are not even read from disk.
        """
        if zone_id and zone_id in self.engines:
            yield zone_id

        def far_and_distance(zid: str) -> Tuple[bool, float]:
            b = self.zones_cfg[zid].bbox_wgs84
            inside = b.min_lon - 0.02 <= lon <= b.max_lon + 0.02 and b.min_lat - 0.02 <= lat <= b.max_lat + 0.02
            return not inside, (lon - 0.5 * (b.min_lon + b.max_lon)) ** 2 + (lat - 0.5 * (b.min_lat + b.max_lat)) ** 2

        for n, zid in enumerate(sorted(self.engines, key=far_and_distance)):
            if n and far_and_distance(zid)[0]:
                return
            if zid != zone_id:
                yield zid

    def inspect_point(
        self,
        lon: float,
        lat: float,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        hour_solar: float = 13.0,
        use_live_weather: bool = False,
        base_date: Optional[str] = None,
        zone_id: Optional[str] = None,
        public_api: bool = False,
    ) -> Dict[str, Any]:
        best_out: Optional[Dict[str, Any]] = None
        for zid in self._zones_around(lon, lat, zone_id):
            eng = self.engines[zid]
            res = eng.inspect_point(
                lon, lat, species, target_date, scenario, hour_solar, use_live_weather,
                base_date=base_date, public_api=public_api,
            )
            if res.get("in_bounds"):
                res["zone_id"] = zid
                res["zone_name"] = eng.cfg.name
                return res
            if best_out is None or res.get("distance_km", 1e9) < best_out.get("distance_km", 1e9):
                res["nearest_zone_id"] = zid
                best_out = res
        return best_out or {"in_bounds": False, "lon": lon, "lat": lat}

    def get_summary(
        self,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        zone_id: Optional[str] = None,
        base_date: Optional[str] = None,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        zid = zone_id if (zone_id and zone_id in self.engines) else self.default_zone_id
        data = self.engines[zid].get_summary(
            species, target_date, scenario, use_live_weather, base_date=base_date, custom_circle=custom_circle
        )
        data["zone_id"] = zid
        data["active_zones"] = list(self.engines.keys())
        return data

    def forecast_evolution(
        self,
        species: str = "edulis",
        base_date: str = "2026-10-18",
        days: int = 10,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        zone_id: Optional[str] = None,
        lon: Optional[float] = None,
        lat: Optional[float] = None,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        zid = zone_id if (zone_id and zone_id in self.engines) else self.default_zone_id
        if lon is not None and lat is not None:  # the comarca of the point, chosen as its card does
            around = self._zones_around(lon, lat, zone_id)
            zid = next((z for z in around if self.engines[z].cell_at(lon, lat) is not None), zid)
        data = self.engines[zid].forecast_evolution(
            species=species,
            base_date=base_date,
            days=days,
            scenario=scenario,
            use_live_weather=use_live_weather,
            lon=lon,
            lat=lat,
            custom_circle=custom_circle,
        )
        data["zone_id"] = zid
        return data

    def find_improving_sectors(
        self,
        species: str = "edulis",
        base_date: str = "2026-10-18",
        days: int = 10,
        scenario: str = "autumn_bloom",
        use_live_weather: bool = False,
        top_n: int = 5,
        zone_id: Optional[str] = None,
        custom_circle: Optional[Tuple[float, float, float]] = None,
    ) -> Dict[str, Any]:
        """Find top improving sectors over the next `days`, scoped to `zone_id` (and optional circle) when given."""
        zid_norm = zone_id if (zone_id and zone_id in self.engines) else None
        ckey = BoletusEngine._circle_key(custom_circle)
        mode = self._live_mode() if use_live_weather else scenario
        imp_key = (zid_norm, species, base_date, int(days), mode, int(top_n), ckey,
                   findings_key(active_findings(species, self.findings_store)))
        with self._cache_lock:
            if imp_key in self._improving_cache:
                self._improving_cache.move_to_end(imp_key)
                return self._improving_cache[imp_key]

        if zid_norm is not None:
            target_engines = [(zid_norm, self.engines[zid_norm])]
        else:
            target_engines = list(self.engines.items())

        all_sectors: List[Dict[str, Any]] = []
        weather_source = ""
        zone_name = ""
        for zid, eng in target_engines:
            if zid_norm is None and custom_circle is not None and not np.any(eng.build_circle_mask(*custom_circle)):
                continue
            res = eng.find_improving_sectors(
                species=species,
                base_date=base_date,
                days=days,
                scenario=scenario,
                use_live_weather=use_live_weather,
                top_n=top_n,
                custom_circle=custom_circle,
            )
            weather_source = res["weather_source"]
            if zid_norm is not None:
                zone_name = res.get("zone_name") or eng.cfg.name
            for sec in res["sectors"]:
                sec_copy = dict(sec)
                sec_copy["zone_id"] = zid
                all_sectors.append(sec_copy)

        improving = [s for s in all_sectors if s["delta_pct"] >= 1.5]
        if improving:
            improving.sort(key=lambda x: (x["delta_pct"], x["future_peak_pct"]), reverse=True)
            chosen = improving[:top_n]
            ranking_mode = "improving"
        else:
            all_sectors.sort(key=lambda x: x["future_peak_pct"], reverse=True)
            chosen = all_sectors[:top_n]
            ranking_mode = "best_resilient"

        out_mz = {
            "zone_id": zid_norm,
            "zone_name": zone_name,
            "species": species,
            "base_date": base_date,
            "days": days,
            "mode": ranking_mode,
            "weather_source": weather_source,
            "weather_source_label": _public_weather_source_label(weather_source),
            "weather_mode": _classify_weather_mode(weather_source),
            "sectors": chosen,
        }
        if not use_live_weather or mode == self._live_mode():
            with self._cache_lock:
                self._improving_cache[imp_key] = out_mz
                if len(self._improving_cache) > 64:
                    self._improving_cache.popitem(last=False)
        return out_mz

    def render_terrain_rgb_tile(
        self,
        z: int,
        x: int,
        y: int,
        allowed_zones: Optional[Iterable[str]] = None,
    ) -> bytes:
        target_ids = self._resolve_target_zone_ids(allowed_zones)
        zones_key = tuple(target_ids) if allowed_zones is not None else None
        tkey = (z, x, y, zones_key)
        def draw() -> bytes:
            tile_min_lon, tile_min_lat, tile_max_lon, tile_max_lat = tile_bounds_wgs84(z, x, y)
            pad_deg = 0.045
            base_elev = 400.0
            w_sum = np.zeros((256, 256), dtype=np.float64)
            delta_sum = np.zeros((256, 256), dtype=np.float64)
            in_count = np.zeros((256, 256), dtype=np.float64)
            in_elev_sum = np.zeros((256, 256), dtype=np.float64)
            any_overlap = False

            for zid in target_ids:
                b = self.zones_cfg[zid].bbox_wgs84
                if (
                    tile_max_lon < b.min_lon - pad_deg
                    or tile_min_lon > b.max_lon + pad_deg
                    or tile_max_lat < b.min_lat - pad_deg
                    or tile_min_lat > b.max_lat + pad_deg
                ):
                    continue
                eng = self.engines[zid]
                contrib = eng._zone_terrain_contrib(z, x, y, base_elev=base_elev)
                if contrib is None:
                    continue
                any_overlap = True
                taper, edge_elev = contrib
                interior = taper >= 0.999
                if np.any(interior):
                    in_count += interior.astype(np.float64)
                    in_elev_sum += np.where(interior, edge_elev, 0.0)
                w_sum += taper
                delta_sum += taper * (edge_elev - base_elev)

            if not any_overlap:
                elev = np.full((256, 256), base_elev, dtype=np.float64)
            else:
                blended = base_elev + delta_sum / np.maximum(w_sum, 1.0)
                has_in = in_count > 0.0
                elev = np.where(has_in, in_elev_sum / np.maximum(in_count, 1.0), blended)

            encoded = np.clip(np.rint((elev + 10000.0) * 10.0), 0, 16777215).astype(np.uint32)
            r = ((encoded >> 16) & 0xFF).astype(np.uint8)
            g = ((encoded >> 8) & 0xFF).astype(np.uint8)
            b_ch = (encoded & 0xFF).astype(np.uint8)
            return BoletusEngine._encode_png(np.stack([r, g, b_ch], axis=-1), "RGB")

        return self._terrain_tile_cache.get_or_make(tkey, draw)

    def render_layer_tile(
        self,
        layer: str,
        z: int,
        x: int,
        y: int,
        species: str = "edulis",
        target_date: str = "2026-10-18",
        scenario: str = "autumn_bloom",
        hour_solar: float = 13.0,
        use_live_weather: bool = False,
        hide_prohibited: bool = True,
        base_date: Optional[str] = None,
        allowed_zones: Optional[Iterable[str]] = None,
    ) -> bytes:
        target_ids = self._resolve_target_zone_ids(allowed_zones)
        zones_key = tuple(target_ids) if allowed_zones is not None else None
        effective_base = BoletusEngine._resolve_effective_base_date(
            target_date,
            use_live_weather=use_live_weather,
            base_date=base_date,
        )
        mode = self._live_mode() if use_live_weather else scenario
        lkey = (
            layer, z, x, y, species, target_date[:10], mode,
            round(float(hour_solar), 1) if layer == "sun_instant" else None,
            bool(hide_prohibited) if layer == "suitability" else False,
            effective_base,
            zones_key,
            findings_key(active_findings(species, self.findings_store)) if layer in PERSONAL_LAYERS else None,
        )
        def draw() -> bytes:
            tile_min_lon, tile_min_lat, tile_max_lon, tile_max_lat = tile_bounds_wgs84(z, x, y)
            pad_deg = 0.015
            canvas = np.zeros((256, 256, 4), dtype=np.uint8)
            for zid in target_ids:
                b = self.zones_cfg[zid].bbox_wgs84
                if (
                    tile_max_lon < b.min_lon - pad_deg
                    or tile_min_lon > b.max_lon + pad_deg
                    or tile_max_lat < b.min_lat - pad_deg
                    or tile_min_lat > b.max_lat + pad_deg
                ):
                    continue
                eng = self.engines[zid]
                arr = eng._render_layer_rgba(
                    layer=layer, z=z, x=x, y=y, species=species,
                    target_date=target_date, scenario=scenario,
                    hour_solar=hour_solar, use_live_weather=use_live_weather,
                    hide_prohibited=hide_prohibited,
                    base_date=base_date,
                )
                if arr is None:
                    continue
                mask = arr[:, :, 3] > canvas[:, :, 3]
                canvas[mask] = arr[mask]

            return BoletusEngine._encode_png(canvas, "RGBA")

        return self._layer_tile_cache.get_or_make(lkey, draw, keep=lambda _: not use_live_weather or mode == self._live_mode())

"""Physical microclimate downscaling from coarse weather series to the 10-50m terrain grid."""

from typing import Any, Dict, Optional, Tuple
import numpy as np

from .open_meteo import DailyWeatherSeries


def terrain_terms(
    static_layers: Dict[str, np.ndarray],
    ref_elevation_m: float,
    solar_key: str = "solar_mid_autumn",
    interception_max: float = 1.2,
    solar_stats: Optional[Tuple[float, float]] = None,
) -> Dict[str, np.ndarray]:
    """The part of the downscaling that does not depend on the weather: half of its time, and the same for every day."""
    dem = static_layers["dem"].astype(np.float32)
    twi = static_layers["twi"].astype(np.float32)
    fcc = static_layers["fcc_pct"].astype(np.float32) / np.float32(100.0)
    wind_exp = static_layers["wind_exposure"].astype(np.float32)
    sand_pct = static_layers["soil_sand_pct"].astype(np.float32)
    solar = static_layers.get(solar_key, static_layers["solar_mid_autumn"]).astype(np.float32)

    # Solar radiation anomaly (centered around mean, normalized)
    if solar_stats is not None:
        solar_mean = float(solar_stats[0])
        solar_std = max(float(solar_stats[1]), 0.25)
    else:
        solar_mean = float(np.mean(solar, dtype=np.float64))
        solar_std = max(float(np.std(solar, dtype=np.float64)), 0.25)
    solar_anom = np.clip((solar - np.float32(solar_mean)) / np.float32(solar_std), np.float32(-2.5), np.float32(2.5)).astype(np.float32)
    elev_diff = (dem - np.float32(ref_elevation_m)).astype(np.float32)
    return {
        "elev_diff": elev_diff,
        # Open clearings heat/cool faster with solar radiation; dense canopy buffers temperature
        "rad_temp_offset": (np.float32(1.45) * solar_anom * (np.float32(1.0) - np.float32(0.65) * fcc)).astype(np.float32),
        # Mountains receive slightly more rain than valley ref station (+3.5% per 100 m)
        "orographic_factor": np.clip(np.float32(1.0) + np.float32(0.00035) * elev_diff, np.float32(0.85), np.float32(1.30)).astype(np.float32),
        # Dense canopy intercepts ~0.4 - 1.2 mm per rainy day (LOYO-calibrated on Madrid GBIF)
        "interception_mm": (np.float32(interception_max) * (fcc ** np.float32(1.3))).astype(np.float32),
        # Sheltered valleys & forest interior reduce wind substantially
        "wind_open": (np.float32(0.45) + np.float32(0.85) * wind_exp).astype(np.float32),
        "wind_canopy": (np.float32(1.0) - np.float32(0.55) * fcc).astype(np.float32),
        # Local ET0 multiplier from solar radiation and canopy shade
        "et0_shade": ((np.float32(0.55) + np.float32(0.22) * solar_anom) * (np.float32(1.0) - np.float32(0.60) * fcc)).astype(np.float32),
        # TWI redistribution: wet hollows hold moisture longer, ridges dry faster
        "twi_moisture": (np.float32(0.045) * np.clip((twi - np.float32(6.8)) / np.float32(2.5), np.float32(-1.0), np.float32(1.5))).astype(np.float32),
        "drainage_sand_factor": np.clip(np.float32(1.0) - np.float32(0.004) * (sand_pct - np.float32(60.0)), np.float32(0.85), np.float32(1.12)).astype(np.float32),
        # Sheltered, convergent valley bottoms (high TWI, low wind exposure, lower canopy cover) pool cold air
        "valley_hollow": (
            np.clip((twi - np.float32(7.4)) / np.float32(3.2), np.float32(0.0), np.float32(1.0))
            * np.clip(np.float32(1.0) - wind_exp * np.float32(1.15), np.float32(0.0), np.float32(1.0))
        ).astype(np.float32),
        "canopy_buffer": (np.float32(1.0) - np.float32(0.35) * fcc).astype(np.float32),
    }


def species_signals(profile: Optional[Dict[str, Any]]) -> Tuple[int, int, float, float, float]:
    """Rain-pulse days, frost ramp and wind limit of a species. Species with the same ones share their maps."""
    p = profile or {}
    lag, frost = p.get("rain_pulse_lag_days"), p.get("frost_soil_ramp")
    pulse_lo, pulse_hi = (int(lag[0]), int(lag[1])) if lag and len(lag) >= 2 else (8, 22)
    frost_lo, frost_hi = (float(frost[0]), float(frost[1])) if frost and len(frost) >= 2 else (2.5, 6.0)
    return pulse_lo, pulse_hi, frost_lo, frost_hi, float(p.get("wind_threshold_kmh", 18.0))


def _rain_reaching_ground(terrain: Dict[str, np.ndarray], weather: DailyWeatherSeries, days_ago: int) -> Optional[np.ndarray]:
    rain = float(weather.precip_mm[len(weather.precip_mm) - 1 - days_ago])
    if rain <= 0.2:
        return None
    out = np.float32(rain) * terrain["orographic_factor"]
    out -= terrain["interception_mm"]
    return np.maximum(out, np.float32(0.0), out=out)


def weather_maps(terrain: Dict[str, np.ndarray], weather: DailyWeatherSeries, lambda_decay: float = 0.030) -> Dict[str, np.ndarray]:
    """The maps of a day that are the same for every species."""
    lapse_offset = -0.0065 * terrain["elev_diff"]  # -0.65 C per 100 m elevation gain
    rad_temp_offset = terrain["rad_temp_offset"]
    t_soil_latest = weather.soil_temp_c[-1] + lapse_offset + rad_temp_offset
    t_soil_5d = float(np.mean(weather.soil_temp_c[-5:])) + lapse_offset + rad_temp_offset
    t_soil_min_5d = float(np.min(weather.soil_temp_c[-5:])) + lapse_offset + 0.5 * rad_temp_offset

    # Orographic precipitation & canopy interception -> Antecedent Precipitation Index (API)
    api = np.zeros_like(terrain["elev_diff"], dtype=np.float32)
    for k in range(min(len(weather.precip_mm), 26)):
        p_eff = _rain_reaching_ground(terrain, weather, k)
        if p_eff is not None:
            p_eff *= np.float32(np.exp(-lambda_decay * k))
            api += p_eff

    # Local wind & evapotranspiration adjustment -> soil moisture redistribution
    effective_wind = float(np.mean(weather.wind_kmh[-5:])) * terrain["wind_open"] * terrain["wind_canopy"]
    et0_mean = float(np.mean(weather.et0_mm[-7:]))
    local_et0_factor = np.clip(terrain["et0_shade"] + 0.012 * effective_wind, 0.15, 1.8)
    soil_moisture_local = (
        float(weather.soil_moisture[-1])
        + 0.0014 * (api - 35.0)
        + terrain["twi_moisture"]
        - 0.028 * (local_et0_factor - 0.7) * (et0_mean / 2.2)
    ) * terrain["drainage_sand_factor"]

    # Nocturnal minimum air temperature & valley cold-air pooling (radiative thermal inversion)
    ref_tmin = (
        float(weather.temp_min_c[-1])
        if weather.temp_min_c is not None and len(weather.temp_min_c) > 0
        else float(weather.temp_2m_c[-1]) - 4.0
    )
    calm_factor = float(np.clip(1.0 - max(float(weather.wind_kmh[-1]) - 6.0, 0.0) / 14.0, 0.0, 1.0))
    valley_inversion_raw = -1.8 * calm_factor * terrain["valley_hollow"] * terrain["canopy_buffer"]
    # Express spatial cold-air pooling as a zero-mean topographic anomaly across multi-pixel grids so
    # valley hollows cool relative to exposed ridges without double-subtracting station/zone T_min offsets.
    if valley_inversion_raw.size > 1:
        valley_inversion_c = valley_inversion_raw - float(np.mean(valley_inversion_raw))
    else:
        valley_inversion_c = valley_inversion_raw
    # Nocturnal T_min has a shallower vertical lapse rate (-0.45 C / 100 m) than daytime/soil T
    air_temp_min_c = ref_tmin + -0.0045 * terrain["elev_diff"] + valley_inversion_c

    return {
        "soil_temp_c": t_soil_5d.astype(np.float32),
        "soil_temp_latest_c": t_soil_latest.astype(np.float32),
        "soil_temp_min_5d_c": t_soil_min_5d.astype(np.float32),
        "air_temp_min_c": air_temp_min_c.astype(np.float32),
        "valley_inversion_c": valley_inversion_c.astype(np.float32),
        "api_mm": api.astype(np.float32),
        "rain_29d_mm": (_rain_sum(weather, 29) * terrain["orographic_factor"]).astype(np.float32),
        "soil_moisture": np.clip(soil_moisture_local, 0.05, 0.52).astype(np.float32),
        "effective_wind_kmh": effective_wind.astype(np.float32),
    }


def shock_maps(
    terrain: Dict[str, np.ndarray], weather: DailyWeatherSeries, signals: Tuple[int, int, float, float, float]
) -> Dict[str, np.ndarray]:
    """Rain pulse and thermal shock (8-22 days default for Boletus; parameterized per species)."""
    pulse_lo, pulse_hi, frost_lo, frost_hi, wind_thresh_kmh = signals
    rain_pulse_window = np.zeros_like(terrain["elev_diff"], dtype=np.float32)
    for k in range(pulse_lo, min(len(weather.precip_mm), pulse_hi + 1)):
        p_eff = _rain_reaching_ground(terrain, weather, k)
        if p_eff is not None:
            rain_pulse_window += p_eff
    rain_trigger = np.clip((rain_pulse_window - 4.0) / 20.0, 0.0, 1.0)
    # Recent soil cooling without lethal frost favors primordia formation
    t_soil_min_5d = float(np.min(weather.soil_temp_c[-5:])) + -0.0065 * terrain["elev_diff"] + 0.5 * terrain["rad_temp_offset"]
    frost_penalty = np.clip((t_soil_min_5d - frost_lo) / max(frost_hi - frost_lo, 0.5), 0.0, 1.0)
    # Desiccating wind penalty (open pastures allow slightly higher wind before desiccating)
    effective_wind = float(np.mean(weather.wind_kmh[-5:])) * terrain["wind_open"] * terrain["wind_canopy"]
    wind_penalty = np.clip(1.0 - np.maximum(effective_wind - wind_thresh_kmh, 0.0) / 18.0, 0.15, 1.0)
    return {
        "rain_pulse_10_20d_mm": rain_pulse_window.astype(np.float32),
        "thermal_shock_score": np.clip(rain_trigger * frost_penalty * wind_penalty, 0.0, 1.0).astype(np.float32),
    }


def rule_maps(terrain: Dict[str, np.ndarray], weather: DailyWeatherSeries, profile: Optional[Dict[str, Any]]) -> Dict[str, np.ndarray]:
    """Plain signals for species with a fitted `fruiting_rule` (níscalo, seta de cardo)."""
    rule = (profile or {}).get("fruiting_rule")
    if not rule:
        return {}
    return {
        "rule_rain_mm": (_rain_sum(weather, int(rule["rain_days"])) * terrain["orographic_factor"]).astype(np.float32),
        "rule_temp_c": (float(np.mean(weather.temp_2m_c[-20:])) + -0.0065 * terrain["elev_diff"]).astype(np.float32),
    }


def downscale_microclimate(
    static_layers: Dict[str, np.ndarray],
    weather: DailyWeatherSeries,
    solar_key: str = "solar_mid_autumn",
    lambda_decay: float = 0.030,
    interception_max: float = 1.2,
    solar_stats: Optional[Tuple[float, float]] = None,
    profile: Optional[Dict[str, Any]] = None,
    terrain: Optional[Dict[str, np.ndarray]] = None,
) -> Dict[str, np.ndarray]:
    """Downscale coarse meteorological series to every terrain pixel.

    Computes:
      - soil_temp_c: Lapse-rate adjusted (-0.65 C / 100 m) + topographic solar heating * (1 - 0.65*FCC)
      - api_mm: Antecedent Precipitation Index (25d exponential decay) adjusted by orographic gain & canopy interception
      - soil_moisture: Local volumetric soil moisture adjusted by TWI convergence, solar/wind ET0, and sand drainage
      - thermal_shock_score: Biological trigger [0..1] detecting rain pulse 10-20d prior + optimal post-rain cooling without frost
      - effective_wind_kmh: Local wind speed attenuated inside sheltered valleys & dense forest canopies

    `terrain`: `terrain_terms` of the same layers, reference altitude and light, for callers that run many days in a row.
    """
    if terrain is None:
        terrain = terrain_terms(static_layers, weather.ref_elevation_m, solar_key, interception_max, solar_stats)
    return {
        **weather_maps(terrain, weather, lambda_decay),
        **shock_maps(terrain, weather, species_signals(profile)),
        **rule_maps(terrain, weather, profile),
    }


def _rain_sum(weather: DailyWeatherSeries, days: int) -> float:
    """Rain of the last `days` days. Days older than the window come from `prior_precip_mm`; any still missing
    count as the average day of what is known, never as dry."""
    prior = weather.prior_precip_mm
    known = np.asarray(weather.precip_mm if prior is None else np.concatenate([prior, weather.precip_mm]), dtype=np.float64)
    recent = known[-days:]
    return float(np.sum(recent)) * days / max(len(recent), 1)

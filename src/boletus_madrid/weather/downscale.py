"""Physical microclimate downscaling from coarse weather series to the 10-50m terrain grid."""

from typing import Any, Dict, Optional, Tuple
import numpy as np

from .open_meteo import DailyWeatherSeries


def downscale_microclimate(
    static_layers: Dict[str, np.ndarray],
    weather: DailyWeatherSeries,
    solar_key: str = "solar_mid_autumn",
    lambda_decay: float = 0.030,
    interception_max: float = 1.2,
    solar_stats: Optional[Tuple[float, float]] = None,
    profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, np.ndarray]:
    """Downscale coarse meteorological series to every terrain pixel.

    Computes:
      - soil_temp_c: Lapse-rate adjusted (-0.65 C / 100 m) + topographic solar heating * (1 - 0.65*FCC)
      - api_mm: Antecedent Precipitation Index (25d exponential decay) adjusted by orographic gain & canopy interception
      - soil_moisture: Local volumetric soil moisture adjusted by TWI convergence, solar/wind ET0, and sand drainage
      - thermal_shock_score: Biological trigger [0..1] detecting rain pulse 10-20d prior + optimal post-rain cooling without frost
      - effective_wind_kmh: Local wind speed attenuated inside sheltered valleys & dense forest canopies
    """
    dem = static_layers["dem"].astype(np.float64)
    twi = static_layers["twi"].astype(np.float64)
    fcc = static_layers["fcc_pct"].astype(np.float64) / 100.0
    wind_exp = static_layers["wind_exposure"].astype(np.float64)
    sand_pct = static_layers["soil_sand_pct"].astype(np.float64)
    solar = static_layers.get(solar_key, static_layers["solar_mid_autumn"]).astype(np.float64)

    # 1. Solar radiation anomaly (centered around mean, normalized)
    if solar_stats is not None:
        solar_mean = float(solar_stats[0])
        solar_std = max(float(solar_stats[1]), 0.25)
    else:
        solar_mean = float(np.mean(solar))
        solar_std = max(float(np.std(solar)), 0.25)
    solar_anom = np.clip((solar - solar_mean) / solar_std, -2.5, 2.5)

    # 2. Downscaled current & 5-day mean soil temperature
    elev_diff = dem - weather.ref_elevation_m
    lapse_offset = -0.0065 * elev_diff  # -0.65 C per 100 m elevation gain

    # Open clearings heat/cool faster with solar radiation; dense canopy buffers temperature
    rad_temp_offset = 1.45 * solar_anom * (1.0 - 0.65 * fcc)

    t_soil_latest = weather.soil_temp_c[-1] + lapse_offset + rad_temp_offset
    t_soil_5d = float(np.mean(weather.soil_temp_c[-5:])) + lapse_offset + rad_temp_offset
    t_soil_min_5d = float(np.min(weather.soil_temp_c[-5:])) + lapse_offset + 0.5 * rad_temp_offset

    # 3. Orographic precipitation & Canopy Interception -> Antecedent Precipitation Index (API)
    # Mountains receive slightly more rain than valley ref station (+3.5% per 100 m)
    orographic_factor = np.clip(1.0 + 0.00035 * elev_diff, 0.85, 1.30)
    # Dense canopy intercepts ~0.4 - 1.2 mm per rainy day (LOYO-calibrated on Madrid GBIF)
    interception_mm = interception_max * (fcc ** 1.3)

    # Species-specific lag window, frost floor, and wind desiccation threshold (defaults preserve exact Boletus behavior)
    lag_cfg = (profile or {}).get("rain_pulse_lag_days")
    if lag_cfg and len(lag_cfg) >= 2:
        pulse_lo, pulse_hi = int(lag_cfg[0]), int(lag_cfg[1])
    else:
        pulse_lo, pulse_hi = 8, 22
    frost_cfg = (profile or {}).get("frost_soil_ramp")
    if frost_cfg and len(frost_cfg) >= 2:
        frost_lo, frost_hi = float(frost_cfg[0]), float(frost_cfg[1])
    else:
        frost_lo, frost_hi = 2.5, 6.0
    wind_thresh_kmh = float((profile or {}).get("wind_threshold_kmh", 18.0))

    n = len(weather.precip_mm)
    lookback = min(n, 26)
    pulse_lookback = min(n, max(lookback, pulse_hi + 1))
    api = np.zeros_like(dem, dtype=np.float64)
    rain_pulse_window = np.zeros_like(dem, dtype=np.float64)

    for k in range(pulse_lookback):
        p_raw = float(weather.precip_mm[n - 1 - k])
        if p_raw > 0.2:
            p_oro = p_raw * orographic_factor
            p_eff = np.maximum(p_oro - interception_mm, 0.0)
            if k < lookback:
                api += p_eff * np.exp(-lambda_decay * k)
            if pulse_lo <= k <= pulse_hi:
                rain_pulse_window += p_eff

    # 4. Local wind & Evapotranspiration adjustment -> Soil moisture redistribution
    # Sheltered valleys & forest interior reduce wind substantially
    wind_ref = float(np.mean(weather.wind_kmh[-5:]))
    effective_wind = wind_ref * (0.45 + 0.85 * wind_exp) * (1.0 - 0.55 * fcc)

    # Local ET0 multiplier from solar radiation, wind, and canopy shade
    et0_mean = float(np.mean(weather.et0_mm[-7:]))
    local_et0_factor = np.clip((0.55 + 0.22 * solar_anom) * (1.0 - 0.60 * fcc) + 0.012 * effective_wind, 0.15, 1.8)

    # TWI redistribution: wet hollows hold moisture longer, ridges dry faster
    twi_norm = np.clip((twi - 6.8) / 2.5, -1.0, 1.5)
    drainage_sand_factor = np.clip(1.0 - 0.004 * (sand_pct - 60.0), 0.85, 1.12)

    base_sm = float(weather.soil_moisture[-1])
    soil_moisture_local = (
        base_sm
        + 0.0014 * (api - 35.0)
        + 0.045 * twi_norm
        - 0.028 * (local_et0_factor - 0.7) * (et0_mean / 2.2)
    ) * drainage_sand_factor
    soil_moisture_local = np.clip(soil_moisture_local, 0.05, 0.52)

    # 5. Thermal shock & phenological lag window (8-22 days default for Boletus; parameterized per species)
    rain_trigger = np.clip((rain_pulse_window - 4.0) / 20.0, 0.0, 1.0)
    # Recent soil cooling without lethal frost favors primordia formation
    frost_span = max(frost_hi - frost_lo, 0.5)
    frost_penalty = np.clip((t_soil_min_5d - frost_lo) / frost_span, 0.0, 1.0)
    # Desiccating wind penalty (open pastures allow slightly higher wind before desiccating)
    wind_penalty = np.clip(1.0 - np.maximum(effective_wind - wind_thresh_kmh, 0.0) / 18.0, 0.15, 1.0)

    thermal_shock_score = np.clip(rain_trigger * frost_penalty * wind_penalty, 0.0, 1.0)

    # 6. Nocturnal minimum air temperature & valley cold-air pooling (radiative thermal inversion)
    ref_tmin = (
        float(weather.temp_min_c[-1])
        if weather.temp_min_c is not None and len(weather.temp_min_c) > 0
        else float(weather.temp_2m_c[-1]) - 4.0
    )
    calm_factor = float(np.clip(1.0 - max(float(weather.wind_kmh[-1]) - 6.0, 0.0) / 14.0, 0.0, 1.0))
    # Sheltered, convergent valley bottoms (high TWI, low wind exposure, lower canopy cover) pool cold air
    valley_hollow = np.clip((twi - 7.4) / 3.2, 0.0, 1.0) * np.clip(1.0 - wind_exp * 1.15, 0.0, 1.0)
    canopy_buffer = 1.0 - 0.35 * fcc
    valley_inversion_raw = -1.8 * calm_factor * valley_hollow * canopy_buffer
    # Express spatial cold-air pooling as a zero-mean topographic anomaly across multi-pixel grids so
    # valley hollows cool relative to exposed ridges without double-subtracting station/zone T_min offsets.
    if valley_inversion_raw.size > 1:
        valley_inversion_c = valley_inversion_raw - float(np.mean(valley_inversion_raw))
    else:
        valley_inversion_c = valley_inversion_raw
    # Nocturnal T_min has a shallower vertical lapse rate (-0.45 C / 100 m) than daytime/soil T
    tmin_lapse_offset = -0.0045 * elev_diff
    air_temp_min_c = ref_tmin + tmin_lapse_offset + valley_inversion_c

    out = {
        "soil_temp_c": t_soil_5d.astype(np.float32),
        "soil_temp_latest_c": t_soil_latest.astype(np.float32),
        "soil_temp_min_5d_c": t_soil_min_5d.astype(np.float32),
        "air_temp_min_c": air_temp_min_c.astype(np.float32),
        "valley_inversion_c": valley_inversion_c.astype(np.float32),
        "api_mm": api.astype(np.float32),
        "rain_pulse_10_20d_mm": rain_pulse_window.astype(np.float32),
        "rain_29d_mm": (_rain_sum(weather, 29) * orographic_factor).astype(np.float32),
        "soil_moisture": soil_moisture_local.astype(np.float32),
        "effective_wind_kmh": effective_wind.astype(np.float32),
        "thermal_shock_score": thermal_shock_score.astype(np.float32),
    }

    # 7. Plain signals for species with a fitted `fruiting_rule` (níscalo, seta de cardo)
    rule = (profile or {}).get("fruiting_rule")
    if rule:
        out["rule_rain_mm"] = (_rain_sum(weather, int(rule["rain_days"])) * orographic_factor).astype(np.float32)
        out["rule_temp_c"] = (float(np.mean(weather.temp_2m_c[-20:])) + lapse_offset).astype(np.float32)
    return out


def _rain_sum(weather: DailyWeatherSeries, days: int) -> float:
    """Rain of the last `days` days. Days older than the window come from `prior_precip_mm`; any still missing
    count as the average day of what is known, never as dry."""
    prior = weather.prior_precip_mm
    known = np.asarray(weather.precip_mm if prior is None else np.concatenate([prior, weather.precip_mm]), dtype=np.float64)
    recent = known[-days:]
    return float(np.sum(recent)) * days / max(len(recent), 1)

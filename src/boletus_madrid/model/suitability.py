"""Fuzzy biophysical suitability model for Boletus species."""

from typing import Any, Dict
import numpy as np

from ..geo.pilot_data import HOST_CODES


def smooth_trapezoid(
    x: np.ndarray,
    low_zero: float,
    opt_low: float,
    opt_high: float,
    high_zero: float,
) -> np.ndarray:
    """Smooth raised-cosine trapezoidal fuzzy membership function in [0, 1]."""
    arr = np.asarray(x, dtype=np.float64)
    out = np.zeros_like(arr, dtype=np.float64)

    # Optimal plateau
    plateau = (arr >= opt_low) & (arr <= opt_high)
    out[plateau] = 1.0

    # Rising ramp
    if opt_low > low_zero:
        rise = (arr > low_zero) & (arr < opt_low)
        t = (arr[rise] - low_zero) / (opt_low - low_zero)
        out[rise] = 0.5 * (1.0 - np.cos(np.pi * t))

    # Falling ramp
    if high_zero > opt_high:
        fall = (arr > opt_high) & (arr < high_zero)
        t = (high_zero - arr[fall]) / (high_zero - opt_high)
        out[fall] = 0.5 * (1.0 - np.cos(np.pi * t))

    return np.clip(out, 0.0, 1.0)


def compute_static_habitat(
    static_layers: Dict[str, np.ndarray],
    profile: Dict[str, Any],
    season_solar_key: str = "solar_mid_autumn",
) -> Dict[str, np.ndarray]:
    """Compute static habitat suitability H(x, y) in [0, 1] and component scores."""
    dem = static_layers["dem"]
    slope = static_layers["slope_deg"]
    fcc = static_layers["fcc_pct"]
    ph = static_layers["soil_ph"]
    twi = static_layers["twi"]
    northness = static_layers["northness"]
    host_id = np.rint(static_layers["host_id"]).astype(np.int16)

    # 1. Host tree / shrub compatibility
    hosts_cfg = profile["preferred_hosts"]
    host_score = np.zeros_like(dem, dtype=np.float64)
    for code, name in HOST_CODES.items():
        host_score[host_id == code] = float(hosts_cfg.get(name, 0.0))

    # 2. Elevation suitability
    el = profile["elevation_m"]
    elev_score = smooth_trapezoid(dem, el["min"], el["opt_low"], el["opt_high"], el["max"])

    # 3. Slope suitability (steep slopes erode litter & shed water too fast)
    sl = profile["slope_deg"]
    slope_score = smooth_trapezoid(slope, -1.0, 0.0, sl["opt_high"], sl["max"])

    # 4. Canopy cover (FCC %)
    fc = profile["fcc_percent"]
    fcc_score = smooth_trapezoid(fcc, fc["min"], fc["opt_low"], fc["opt_high"], fc["max"])

    # 5. Soil pH
    ph_cfg = profile["soil_ph"]
    ph_score = smooth_trapezoid(ph, ph_cfg["min"], ph_cfg["opt_low"], ph_cfg["opt_high"], ph_cfg["max"])

    # 6. Topographic Wetness Index (prefers convergent moist hollows without bogging)
    twi_score = smooth_trapezoid(twi, 3.8, 5.8, 9.6, 12.2)

    # 7. Seasonal aspect / solar preference
    pref = profile.get("aspect_preference", "cool_early_warm_late")
    if pref == "warm_south":
        # B. aereus prefers south/west warm slopes
        aspect_score = np.clip(0.75 - 0.25 * northness, 0.45, 1.0)
    elif pref in ("cool_humid", "cool_moderated"):
        # Prefers north/east cool slopes, gentle moderation
        aspect_score = np.clip(0.78 + 0.22 * northness, 0.50, 1.0)
    else:
        # cool_early_warm_late: shifts from northness (+ in Sept) to southness (- in Nov)
        if season_solar_key == "solar_early_autumn":
            aspect_score = np.clip(0.76 + 0.24 * northness, 0.48, 1.0)
        elif season_solar_key == "solar_late_autumn":
            aspect_score = np.clip(0.76 - 0.24 * northness, 0.48, 1.0)
        else:
            aspect_score = np.clip(0.84 + 0.14 * northness, 0.65, 1.0)

    # Weighted geometric mean so zero-compatibility hosts or non-habitat zones cleanly drop to 0
    eps = 1e-6
    combined = (
        (np.maximum(host_score, eps) ** 0.30)
        * (np.maximum(elev_score, eps) ** 0.16)
        * (np.maximum(fcc_score, eps) ** 0.16)
        * (np.maximum(ph_score, eps) ** 0.14)
        * (np.maximum(twi_score, eps) ** 0.10)
        * (np.maximum(slope_score, eps) ** 0.08)
        * (np.maximum(aspect_score, eps) ** 0.06)
    )
    static_habitat = np.where(
        (host_score <= 0.01) | (elev_score <= 0.01) | (slope_score <= 0.01) | (ph_score <= 0.01),
        0.0,
        combined,
    )

    return {
        "static_habitat": np.clip(static_habitat, 0.0, 1.0).astype(np.float32),
        "host_score": host_score.astype(np.float32),
        "elev_score": elev_score.astype(np.float32),
        "slope_score": slope_score.astype(np.float32),
        "fcc_score": fcc_score.astype(np.float32),
        "ph_score": ph_score.astype(np.float32),
        "twi_score": twi_score.astype(np.float32),
        "aspect_score": aspect_score.astype(np.float32),
    }


def compute_dynamic_fruiting(
    static_habitat: np.ndarray,
    microclimate: Dict[str, np.ndarray],
    profile: Dict[str, Any],
) -> Dict[str, np.ndarray]:
    """Compute dynamic fruiting index F(x, y, t) and final Boletus suitability."""
    t_soil = microclimate["soil_temp_c"]
    api = microclimate["api_mm"]
    sm = microclimate["soil_moisture"]
    shock = microclimate["thermal_shock_score"]

    tc = profile["soil_temp_c"]
    temp_score = smooth_trapezoid(t_soil, tc["min"], tc["opt_low"], tc["opt_high"], tc["max"])

    ap = profile["api_mm"]
    api_score = smooth_trapezoid(api, ap["min"], ap["opt_low"], ap["opt_high"], ap["max"])

    sm_low, sm_high = profile["soil_moisture_opt"]
    moisture_score = smooth_trapezoid(sm, sm_low * 0.55, sm_low, sm_high, min(sm_high * 1.45, 0.55))

    # Dynamic fruiting requires water + thermal range + shock trigger (LOYO-calibrated on AEMET 2011-2026 + ERA5)
    eps = 1e-6
    api_floor = 0.12
    dynamic_fruiting = (
        (np.maximum(temp_score, eps) ** 0.34)
        * (np.maximum(moisture_score, eps) ** 0.26)
        * (np.maximum(api_score, api_floor) ** 0.18)
        * (np.maximum(0.15 + 0.85 * shock, eps) ** 0.22)
    )
    dynamic_fruiting = np.where((temp_score <= 0.02) | (moisture_score <= 0.02), 0.0, dynamic_fruiting)

    final_suitability = np.clip(static_habitat * dynamic_fruiting, 0.0, 1.0)

    return {
        "dynamic_fruiting": np.clip(dynamic_fruiting, 0.0, 1.0).astype(np.float32),
        "final_suitability": final_suitability.astype(np.float32),
        "temp_score": temp_score.astype(np.float32),
        "api_score": api_score.astype(np.float32),
        "moisture_score": moisture_score.astype(np.float32),
        "shock_score": shock.astype(np.float32),
    }

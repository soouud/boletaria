"""Fuzzy biophysical suitability model for Boletus, Lactarius (níscalo), and Pleurotus (seta de cardo)."""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence, Tuple
import numpy as np
from scipy.ndimage import binary_erosion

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


def compute_season_gate(
    doy: Optional[int],
    season_windows: Optional[Sequence[Sequence[int]]],
    shoulder_days: float = 14.0,
) -> float:
    """Raised-cosine phenological gate in [0, 1] supporting unimodal or bimodal seasons.

    Returns 1.0 when `doy` is None or `season_windows` is omitted (preserves exact Boletus behavior).
    """
    if doy is None or not season_windows:
        return 1.0
    d = ((int(doy) - 1) % 365) + 1
    best = 0.0
    for win in season_windows:
        if len(win) < 2:
            continue
        w0, w1 = int(win[0]), int(win[1])
        if w0 <= w1:
            if w0 <= d <= w1:
                return 1.0
            dist = min(
                abs(d - w0),
                abs(d - w1),
                365 - abs(d - w0),
                365 - abs(d - w1),
            )
        else:
            # Wrap-around window (e.g. Nov..Jan)
            if d >= w0 or d <= w1:
                return 1.0
            dist = min(w0 - d, d - w1)
        if dist < shoulder_days:
            val = 0.5 * (1.0 + float(np.cos(np.pi * dist / shoulder_days)))
            if val > best:
                best = val
    return float(np.clip(best, 0.0, 1.0))


def compute_static_habitat(
    static_layers: Dict[str, np.ndarray],
    profile: Dict[str, Any],
    season_solar_key: str = "solar_mid_autumn",
    elevation_shift_m: float = 0.0,
) -> Dict[str, np.ndarray]:
    """Compute static habitat suitability H(x, y) in [0, 1] and component scores.

    The heights of each profile are those of Guadarrama. `elevation_shift_m` is how many metres higher one would have to
    climb there to find the climate of this comarca: 0 in the centre of Spain, some 600 in the wet valleys of Navarra.

    Supports three ecological guilds:
      - `ectomycorrhizal_mixed` (default: 4 Boletus species — bit-for-bit preserved)
      - `ectomycorrhizal_pine` (Níscalo: strict Pinus + MFE tree_species weights + pine-edge boost)
      - `grassland_eryngium` (Seta de cardo: uses official `open_habitat_id`; returns 0 if absent)
    """
    dem = static_layers["dem"]
    slope = static_layers["slope_deg"]
    fcc = static_layers["fcc_pct"]
    ph = static_layers["soil_ph"]
    twi = static_layers["twi"]
    northness = static_layers["northness"]
    host_id = np.rint(static_layers["host_id"]).astype(np.int16)
    guild = str(profile.get("guild") or "ectomycorrhizal_mixed")

    # 1. Host tree / shrub / open-pasture compatibility
    host_score = np.zeros_like(dem, dtype=np.float64)
    if guild == "grassland_eryngium":
        open_hab_raw = static_layers.get("open_habitat_id")
        if open_hab_raw is None:
            # Never fall back to raw host_id == 0 (which mixes pastures with urban/water/rock)
            zeros = np.zeros_like(dem, dtype=np.float32)
            return {
                "static_habitat": zeros,
                "host_score": zeros.copy(),
                "elev_score": zeros.copy(),
                "slope_score": zeros.copy(),
                "fcc_score": zeros.copy(),
                "ph_score": zeros.copy(),
                "twi_score": zeros.copy(),
                "aspect_score": zeros.copy(),
            }
        open_hab = np.rint(open_hab_raw).astype(np.int16)
        open_weights = profile.get("open_habitat_weights") or {1: 1.0, 2: 0.78, 3: 0.55, 4: 0.30}
        for code_key, weight in open_weights.items():
            host_score[open_hab == int(code_key)] = float(weight)
        if "fire_year" in static_layers:
            host_score = np.where(static_layers["fire_year"] > 0, 0.0, host_score)
    else:
        hosts_cfg = profile["preferred_hosts"]
        for code, name in HOST_CODES.items():
            host_score[host_id == code] = float(hosts_cfg.get(name, 0.0))

        # Fine-grained MFE pine species weighting (only refines live pine pixels; never revives burnt/non-pine pixels)
        tree_sp_weights = profile.get("preferred_tree_species")
        if tree_sp_weights and "tree_species" in static_layers:
            ts_arr = np.rint(static_layers["tree_species"]).astype(np.int16)
            active_pine = host_id == 1
            for sp_code, weight in tree_sp_weights.items():
                host_score[active_pine & (ts_arr == int(sp_code))] = float(weight)
        if guild == "ectomycorrhizal_pine" and "fire_year" in static_layers:
            host_score = np.where(static_layers["fire_year"] > 0, 0.0, host_score)

    # 2. Elevation suitability
    el = profile["elevation_m"]
    elev_score = smooth_trapezoid(dem + elevation_shift_m if elevation_shift_m else dem, el["min"], el["opt_low"], el["opt_high"], el["max"])

    # 3. Slope suitability (steep slopes erode litter & shed water too fast)
    sl = profile["slope_deg"]
    slope_score = smooth_trapezoid(slope, -1.0, 0.0, sl["opt_high"], sl["max"])

    # 4. Canopy cover (FCC %)
    fc = profile["fcc_percent"]
    fcc_score = smooth_trapezoid(fcc, fc["min"], fc["opt_low"], fc["opt_high"], fc["max"])

    # 5. Soil pH
    ph_cfg = profile["soil_ph"]
    ph_score = smooth_trapezoid(ph, ph_cfg["min"], ph_cfg["opt_low"], ph_cfg["opt_high"], ph_cfg["max"])

    # 6. Topographic Wetness Index (prefers convergent moist hollows in forest, well-drained meadows in pasture)
    twi_rng = profile.get("twi_range")
    if twi_rng and len(twi_rng) == 4:
        twi_score = smooth_trapezoid(twi, float(twi_rng[0]), float(twi_rng[1]), float(twi_rng[2]), float(twi_rng[3]))
    else:
        twi_score = smooth_trapezoid(twi, 3.8, 5.8, 9.6, 12.2)

    # 7. Seasonal aspect / solar preference
    pref = profile.get("aspect_preference", "cool_early_warm_late")
    if pref == "warm_south":
        # B. aereus / P. eryngii prefer warm sunlit slopes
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
    sw = profile.get("static_weights")
    if isinstance(sw, dict):
        w_host = float(sw.get("host", 0.30))
        w_elev = float(sw.get("elev", 0.16))
        w_fcc = float(sw.get("fcc", 0.16))
        w_ph = float(sw.get("ph", 0.14))
        w_twi = float(sw.get("twi", 0.10))
        w_slope = float(sw.get("slope", 0.08))
        w_asp = float(sw.get("aspect", 0.06))
    else:
        w_host, w_elev, w_fcc, w_ph, w_twi, w_slope, w_asp = 0.30, 0.16, 0.16, 0.14, 0.10, 0.08, 0.06

    combined = (
        (np.maximum(host_score, eps) ** w_host)
        * (np.maximum(elev_score, eps) ** w_elev)
        * (np.maximum(fcc_score, eps) ** w_fcc)
        * (np.maximum(ph_score, eps) ** w_ph)
        * (np.maximum(twi_score, eps) ** w_twi)
        * (np.maximum(slope_score, eps) ** w_slope)
        * (np.maximum(aspect_score, eps) ** w_asp)
    )

    # Subtle in-memory pine-edge boost for Lactarius deliciosus (prefers thinned stands & pine borders)
    edge_boost = float(profile.get("pine_edge_boost") or 0.0)
    if guild == "ectomycorrhizal_pine" and edge_boost > 0.0 and dem.ndim == 2:
        pine_mask = host_id == 1
        if np.any(pine_mask):
            pine_edge = pine_mask & (~binary_erosion(pine_mask))
            combined = np.where(pine_edge, combined + edge_boost * (1.0 - combined), combined)

    hard_zero = (host_score <= 0.01) | (elev_score <= 0.01) | (slope_score <= 0.01) | (ph_score <= 0.01)
    if guild == "grassland_eryngium":
        # Dense closed forest canopy (fcc_score == 0) cannot host open-pasture Eryngium campestre
        hard_zero = hard_zero | (fcc_score <= 0.01)
    static_habitat = np.where(hard_zero, 0.0, combined)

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


def season_curve(doy: Optional[int], peaks: Sequence[Sequence[float]]) -> float:
    """How usual the species is on a day of the year, in [0, 1]. Each peak: [day, days before, days after, height]."""
    if doy is None:
        return 1.0

    def total(day: float) -> float:
        out = 0.0
        for center, before, after, height in peaks:
            z = (day - center + 183.0) % 366.0 - 183.0
            out += height * float(np.exp(-(z**2) / (2.0 * (before if z < 0 else after) ** 2)))
        return out

    return min(total(float(doy)) / max(total(float(p[0])) for p in peaks), 1.0)


def is_off_season(doy: int, profile: Dict[str, Any]) -> bool:
    """Whether the calendar alone rules the species out on that day, whatever the weather."""
    rule = profile.get("fruiting_rule")
    if rule:
        return season_curve(doy, rule["season_peaks"]) < 0.1
    return compute_season_gate(doy, profile.get("season_windows")) <= 0.0


def frost_guard(soil_temp_min_5d_c: Any, profile: Dict[str, Any]) -> Any:
    """1 on mild days down to 0 on frozen ground, for species with a `fruiting_rule`."""
    ramp = profile.get("frost_soil_ramp")
    frost_lo = float(ramp[0]) if (ramp and len(ramp) >= 2) else 1.5
    # Neutral (>= frost_lo + 0.5 C) -> 1.0; frozen ground (<= frost_lo - 2.0 C) -> 0.0
    return np.clip((np.asarray(soil_temp_min_5d_c, dtype=np.float64) - (frost_lo - 2.0)) / 2.5, 0.0, 1.0)


def wind_guard(effective_wind_kmh: Any) -> Any:
    """1 up to 25 km/h; a severe dry windstorm brings it down to 0.25."""
    return np.clip(1.0 - np.maximum(np.asarray(effective_wind_kmh, dtype=np.float64) - 25.0, 0.0) / 25.0, 0.25, 1.0)


def _fitted_fruiting(
    static_habitat: np.ndarray, microclimate: Dict[str, np.ndarray], profile: Dict[str, Any], doy: Optional[int]
) -> Dict[str, np.ndarray]:
    """Season x rain x temperature, fitted to dated citations (docs/knowledge/meteo/NISCALO_Y_CARDO.md).

    Unlike the Boletus formula it never lowers the score for being too wet: that part ranked days no better than chance.
    Rain is capped at 1.0 so heavy rainfall cannot override freezing temperatures or off-season gates, and lightweight
    acute-freeze / severe desiccating-wind guards dampen extreme field days without altering mild weather.
    """
    rule = profile["fruiting_rule"]
    season = (season_curve(doy, rule["season_peaks"]) + 0.01) ** float(rule["season_power"])
    rain_mm = np.maximum(microclimate["rule_rain_mm"].astype(np.float64), 0.0)
    rain = np.exp(float(rule["rain_weight"]) * (np.sqrt(rain_mm) - np.sqrt(float(rule["rain_full_mm"]))))
    rain = np.minimum(rain, 1.0)
    rain = rain * np.clip(rain_mm / float(rule["rain_min_mm"]), 0.0, 1.0)  # weeks without a drop: nothing comes up
    temp = np.exp(-((microclimate["rule_temp_c"].astype(np.float64) - float(rule["temp_best_c"])) ** 2) / (2.0 * float(rule["temp_spread_c"]) ** 2))

    # Lightweight acute-freeze & severe desiccating-wind guard (neutral 1.0 on normal mild days)
    guard = np.ones_like(rain, dtype=np.float64)
    if "soil_temp_min_5d_c" in microclimate:
        guard = guard * frost_guard(microclimate["soil_temp_min_5d_c"], profile)
    if "effective_wind_kmh" in microclimate:
        guard = guard * wind_guard(microclimate["effective_wind_kmh"])

    # A dry autumn on the best date would still read `floor`: stretch the scale so that it reads close to zero
    floor = float(rule["floor"])
    fruiting = np.clip((season * rain * temp - floor) / (1.0 - floor), 0.0, 1.0) * guard
    return {
        "dynamic_fruiting": fruiting.astype(np.float32),
        "final_suitability": np.clip(static_habitat * fruiting, 0.0, 1.0).astype(np.float32),
        "temp_score": temp.astype(np.float32),
        "api_score": np.clip(rain, 0.0, 1.0).astype(np.float32),
        "season_score": np.broadcast_to(np.float32(min(season, 1.0)), rain.shape),  # one number: it takes no memory
    }


def compute_dynamic_fruiting(
    static_habitat: np.ndarray,
    microclimate: Dict[str, np.ndarray],
    profile: Dict[str, Any],
    doy: Optional[int] = None,
) -> Dict[str, np.ndarray]:
    """Compute dynamic fruiting index F(x, y, t) and final species suitability."""
    if profile.get("fruiting_rule"):
        return _fitted_fruiting(static_habitat, microclimate, profile, doy)
    t_soil = microclimate["soil_temp_c"]
    api = microclimate["api_mm"]
    sm = microclimate["soil_moisture"]
    shock = microclimate["thermal_shock_score"]

    eps = 1e-6
    tc = profile["soil_temp_c"]
    temp_score = smooth_trapezoid(t_soil, tc["min"], tc["opt_low"], tc["opt_high"], tc["max"])

    ap = profile["api_mm"]
    sm_low, sm_high = profile["soil_moisture_opt"]
    # `soft_limits` (docs/knowledge/meteo/MEZCLA_BOLETUS.md): being wet never lowers the score, dry topsoil lowers it
    # without cutting it to zero, and cold soil fades it out instead of dropping 26 points in a hundredth of a degree.
    # What does bring it to zero is a month with almost no rain, or frozen ground.
    soft = profile.get("soft_limits")
    if soft:
        api_score = np.where(api >= ap["opt_low"], 1.0, smooth_trapezoid(api, ap["min"], ap["opt_low"], ap["opt_high"], ap["max"]))
        moisture_score = np.where(sm >= sm_low, 1.0, smooth_trapezoid(sm, sm_low * 0.55, sm_low, sm_high, 0.55))
        moisture_floor = float(soft["dry_soil_floor"])
        limits = np.clip(microclimate["rain_29d_mm"] / float(soft["rain_min_mm"]), 0.0, 1.0) * np.clip(temp_score / float(soft["cold_fade"]), 0.0, 1.0)
    else:
        api_score = smooth_trapezoid(api, ap["min"], ap["opt_low"], ap["opt_high"], ap["max"])
        moisture_score = smooth_trapezoid(sm, sm_low * 0.55, sm_low, sm_high, min(sm_high * 1.45, 0.55))
        moisture_floor, limits = eps, np.where((temp_score <= 0.02) | (moisture_score <= 0.02), 0.0, 1.0)

    # Dynamic fruiting requires water + thermal range + shock trigger (LOYO-calibrated on AEMET 2011-2026 + ERA5)
    api_floor = 0.12
    dw = profile.get("dynamic_weights")
    if isinstance(dw, dict):
        w_t = float(dw.get("temp", 0.34))
        w_m = float(dw.get("moisture", 0.26))
        w_a = float(dw.get("api", 0.18))
        w_s = float(dw.get("shock", 0.22))
    else:
        w_t, w_m, w_a, w_s = 0.34, 0.26, 0.18, 0.22

    dynamic_fruiting = (
        (np.maximum(temp_score, eps) ** w_t)
        * (np.maximum(moisture_score, moisture_floor) ** w_m)
        * (np.maximum(api_score, api_floor) ** w_a)
        * (np.maximum(0.15 + 0.85 * shock, eps) ** w_s)
    )
    dynamic_fruiting = dynamic_fruiting * limits

    season_windows = profile.get("season_windows")
    rare = float(profile.get("off_season_factor") or 0.0)
    season_gate = rare + (1.0 - rare) * compute_season_gate(doy, season_windows)
    if season_windows and doy is not None:
        dynamic_fruiting = dynamic_fruiting * season_gate

    final_suitability = np.clip(static_habitat * dynamic_fruiting, 0.0, 1.0)

    out: Dict[str, np.ndarray] = {
        "dynamic_fruiting": np.clip(dynamic_fruiting, 0.0, 1.0).astype(np.float32),
        "final_suitability": final_suitability.astype(np.float32),
        "temp_score": temp_score.astype(np.float32),
        "api_score": api_score.astype(np.float32),
        "moisture_score": moisture_score.astype(np.float32),
        "shock_score": shock.astype(np.float32, copy=False),
    }
    if season_windows and doy is not None:
        out["season_score"] = np.broadcast_to(np.float32(season_gate), final_suitability.shape)
    return out

#!/usr/bin/env python3
"""Run empirical feature and system-module ablation studies across all 91 GBIF sightings."""

import json
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.calibration import compute_roc_auc
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.suitability import compute_static_habitat, smooth_trapezoid
from boletus_madrid.weather.aemet import fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, _parse_open_meteo_payload

STATIC_WEIGHTS = {
    "host": 0.30,
    "elevation": 0.16,
    "fcc": 0.16,
    "soil_ph": 0.14,
    "twi": 0.10,
    "slope": 0.08,
    "aspect": 0.06,
}

STATIC_GATED = {"host", "elevation", "slope", "soil_ph"}

DYN_WEIGHTS = {
    "temp_suelo": 0.34,
    "humedad_suelo": 0.26,
    "lluvia_api25": 0.18,
    "choque_termico": 0.22,
}


def _recombine_static(comp: dict, drop_var: str = None) -> np.ndarray:
    """Compute exact geometric weighted static score H with optional variable ablated."""
    eps = 1e-6
    active = {k: w for k, w in STATIC_WEIGHTS.items() if k != drop_var}
    w_sum = sum(active.values())
    prod = np.ones_like(comp["host"], dtype=np.float64)
    for k, w in active.items():
        prod *= np.maximum(comp[k], eps) ** (w / w_sum)

    zero_mask = np.zeros_like(prod, dtype=bool)
    for k in STATIC_GATED:
        if k != drop_var:
            zero_mask |= comp[k] <= 0.01
    return np.where(zero_mask, 0.0, np.clip(prod, 0.0, 1.0))


def _extract_dynamic_components(
    dem: float,
    twi: float,
    fcc_pct: float,
    wind_exp: float,
    sand_pct: float,
    solar_anom: float,
    ser: DailyWeatherSeries,
    prof: dict,
    *,
    use_downscaling: bool = True,
    lambda_decay: float = 0.030,
    interception_max: float = 1.2,
    lag_window=(8, 22),
    rain_trig_min: float = 4.0,
    rain_trig_span: float = 20.0,
    frost_min_c: float = 2.5,
):
    fcc = fcc_pct / 100.0
    elev_diff = dem - ser.ref_elevation_m
    if use_downscaling:
        lapse_offset = -0.0065 * elev_diff
        rad_off = 1.45 * solar_anom * (1.0 - 0.65 * fcc)
        orog = float(np.clip(1.0 + 0.00035 * elev_diff, 0.85, 1.30))
        interc = interception_max * (fcc ** 1.3)
    else:
        lapse_offset = 0.0
        rad_off = 0.0
        orog = 1.0
        interc = 0.0

    t_soil_5d = float(np.mean(ser.soil_temp_c[-5:])) + lapse_offset + rad_off
    t_soil_min_5d = float(np.min(ser.soil_temp_c[-5:])) + lapse_offset + 0.5 * rad_off

    n = len(ser.precip_mm)
    lb = min(n, 26)
    p_rev = ser.precip_mm[n - 1 : n - lb - 1 : -1] if n > lb else ser.precip_mm[::-1]
    k_arr = np.arange(len(p_rev), dtype=np.float64)
    p_eff = np.where(p_rev > 0.2, np.maximum(p_rev * orog - interc, 0.0), 0.0)
    api = float(np.sum(p_eff * np.exp(-lambda_decay * k_arr)))

    mask = (k_arr >= lag_window[0]) & (k_arr <= lag_window[1])
    pulse = float(np.sum(p_eff[mask]))

    wind_ref = float(np.mean(ser.wind_kmh[-5:]))
    if use_downscaling:
        eff_wind = wind_ref * (0.45 + 0.85 * wind_exp) * (1.0 - 0.55 * fcc)
        et0_mean = float(np.mean(ser.et0_mm[-7:]))
        local_et0 = float(np.clip((0.55 + 0.22 * solar_anom) * (1.0 - 0.60 * fcc) + 0.012 * eff_wind, 0.15, 1.8))
        twi_norm = float(np.clip((twi - 6.8) / 2.5, -1.0, 1.5))
        sand_f = float(np.clip(1.0 - 0.004 * (sand_pct - 60.0), 0.85, 1.12))
        sm_local = float(np.clip(
            (float(ser.soil_moisture[-1]) + 0.0014 * (api - 35.0) + 0.045 * twi_norm - 0.028 * (local_et0 - 0.7) * (et0_mean / 2.2)) * sand_f,
            0.05, 0.52,
        ))
    else:
        eff_wind = wind_ref
        sm_local = float(np.clip(float(ser.soil_moisture[-1]), 0.05, 0.52))

    wind_pen = float(np.clip(1.0 - max(eff_wind - 18.0, 0.0) / 18.0, 0.15, 1.0))
    rain_trig = float(np.clip((pulse - rain_trig_min) / max(rain_trig_span, 1.0), 0.0, 1.0))
    frost_pen = float(np.clip((t_soil_min_5d - frost_min_c) / 3.5, 0.0, 1.0))
    shock = float(np.clip(rain_trig * frost_pen * wind_pen, 0.0, 1.0))

    tc = prof["soil_temp_c"]
    ts = float(smooth_trapezoid(np.array([t_soil_5d]), tc["min"], tc["opt_low"], tc["opt_high"], tc["max"])[0])
    ap = prof["api_mm"]
    as_ = float(smooth_trapezoid(np.array([api]), ap["min"], ap["opt_low"], ap["opt_high"], ap["max"])[0])
    sm_lo, sm_hi = prof["soil_moisture_opt"]
    ms = float(smooth_trapezoid(np.array([sm_local]), sm_lo * 0.55, sm_lo, sm_hi, min(sm_hi * 1.45, 0.55))[0])
    return ts, ms, as_, shock


def _build_dyn_table(
    samples,
    profiles,
    *,
    use_fused: bool = True,
    use_downscaling: bool = True,
    lambda_decay: float = 0.030,
    interception_max: float = 1.2,
    lag_window=(8, 22),
    rain_trig_min: float = 4.0,
    rain_trig_span: float = 20.0,
    frost_min_c: float = 2.5,
):
    pos_k = "f_pos" if use_fused else "e_pos"
    yr_k = "f_yr_ctrl" if use_fused else "e_yr_ctrl"
    aut_k = "f_aut_ctrl" if use_fused else "e_aut_ctrl"

    data = {"role": [], "h": [], "ts": [], "ms": [], "as": [], "shock": []}

    def _append(role, h_val, vals):
        data["role"].append(role)
        data["h"].append(h_val)
        data["ts"].append(vals[0])
        data["ms"].append(vals[1])
        data["as"].append(vals[2])
        data["shock"].append(vals[3])

    for s in samples:
        p = profiles[s["sp"]]
        vals_pos = _extract_dynamic_components(
            s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom"], s[pos_k], p,
            use_downscaling=use_downscaling, lambda_decay=lambda_decay,
            interception_max=interception_max, lag_window=lag_window,
            rain_trig_min=rain_trig_min, rain_trig_span=rain_trig_span, frost_min_c=frost_min_c,
        )
        _append(0, s["h_150"], vals_pos)
        if s[aut_k]:
            _append(3, s["h_150"], vals_pos)

        for (bdem, btwi, bfcc, bwe, bsa, bsol, bh) in s["bg_coords"]:
            vals_bg = _extract_dynamic_components(
                bdem, btwi, bfcc, bwe, bsa, bsol, s[pos_k], p,
                use_downscaling=use_downscaling, lambda_decay=lambda_decay,
                interception_max=interception_max, lag_window=lag_window,
                rain_trig_min=rain_trig_min, rain_trig_span=rain_trig_span, frost_min_c=frost_min_c,
            )
            _append(1, bh, vals_bg)

        for sc in s[yr_k]:
            vals_yr = _extract_dynamic_components(
                s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p,
                use_downscaling=use_downscaling, lambda_decay=lambda_decay,
                interception_max=interception_max, lag_window=lag_window,
                rain_trig_min=rain_trig_min, rain_trig_span=rain_trig_span, frost_min_c=frost_min_c,
            )
            _append(2, s["h_150"], vals_yr)

        for sc in s[aut_k]:
            vals_au = _extract_dynamic_components(
                s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p,
                use_downscaling=use_downscaling, lambda_decay=lambda_decay,
                interception_max=interception_max, lag_window=lag_window,
                rain_trig_min=rain_trig_min, rain_trig_span=rain_trig_span, frost_min_c=frost_min_c,
            )
            _append(4, s["h_150"], vals_au)

    return {k: np.asarray(v) for k, v in data.items()}


def _score_dynamic_table(tbl, *, drop_var: str = None, api_floor: float = 0.12, shock_base: float = 0.15, w_dyn=DYN_WEIGHTS):
    eps = 1e-6
    terms = {
        "temp_suelo": np.maximum(tbl["ts"], eps),
        "humedad_suelo": np.maximum(tbl["ms"], eps),
        "lluvia_api25": np.maximum(tbl["as"], api_floor),
        "choque_termico": np.maximum(shock_base + (1.0 - shock_base) * tbl["shock"], eps),
    }
    active = {k: w for k, w in w_dyn.items() if k != drop_var}
    w_sum = sum(active.values())
    dyn = np.ones_like(tbl["ts"], dtype=np.float64)
    for k, w in active.items():
        dyn *= terms[k] ** (w / w_sum)

    zero_mask = np.zeros_like(dyn, dtype=bool)
    if drop_var != "temp_suelo":
        zero_mask |= tbl["ts"] <= 0.02
    if drop_var != "humedad_suelo":
        zero_mask |= tbl["ms"] <= 0.02

    dyn = np.where(zero_mask, 0.0, np.clip(dyn, 0.0, 1.0))
    tot = np.clip(tbl["h"] * dyn, 0.0, 1.0)
    return dyn, tot


def _eval_dyn_metrics(tbl, dyn, tot):
    role = tbl["role"]
    m0 = role == 0
    m1 = role == 1
    m2 = role == 2
    m3 = role == 3
    m4 = role == 4
    return {
        "temp_year_auc": round(compute_roc_auc(dyn[m0], dyn[m2]), 3),
        "temp_aut_auc": round(compute_roc_auc(dyn[m3], dyn[m4]), 3),
        "coupled_auc": round(compute_roc_auc(tot[m0], tot[m1]), 3),
        "fn_rate_pct": round(float(np.mean(tot[m0] < 0.25)) * 100.0, 1),
    }


def main():
    t0 = time.perf_counter()
    zones = load_zones_config()
    profiles = load_species_profiles()
    engine = MultiZoneEngine()
    aemet_dir = DATA_DIR / "weather_cache" / "aemet_historical"
    era5_dir = DATA_DIR / "weather_cache" / "era5_yearly"
    gbif_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"

    aemet_hist = {}
    for zid, zcfg in zones.items():
        idema = zcfg.ref_station["idema"]
        f = aemet_dir / f"aemet_hist_{idema}_2010_2026.json"
        aemet_hist[zid] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    records = json.loads(gbif_path.read_text(encoding="utf-8"))
    seen = set()
    clean_recs = []
    for r in records:
        k = (r["species_key"], round(r["lat"], 3), round(r["lon"], 3), r["eventDate"])
        if k not in seen:
            seen.add(k)
            clean_recs.append(r)

    solar_anom_cache = {}
    for zid, z_eng in engine.engines.items():
        for sk in ("solar_early_autumn", "solar_mid_autumn", "solar_late_autumn"):
            s_arr = z_eng.static[sk].astype(np.float64)
            solar_anom_cache[(zid, sk)] = np.clip((s_arr - float(np.mean(s_arr))) / max(float(np.std(s_arr)), 0.25), -2.5, 2.5)

    rng = np.random.default_rng(42)
    era5_cache, fused_cache = {}, {}
    static_comp_cache = {}
    samples = []

    for rec in clean_recs:
        sp = rec["species_key"]
        d_str = rec["eventDate"]
        year = int(d_str[:4])
        month_num = int(d_str[5:7])
        if year < 2010 or year > 2026:
            continue
        insp = engine.inspect_point(rec["lon"], rec["lat"], species=sp, target_date=d_str, scenario="autumn_bloom")
        if not insp.get("in_bounds"):
            continue
        zid = insp["zone_id"]
        z_eng = engine.engines[zid]
        b = z_eng.cfg.bbox_wgs84
        lat_c = round(0.5 * (b.min_lat + b.max_lat), 2)
        lon_c = round(0.5 * (b.min_lon + b.max_lon), 2)
        key = (zid, year)

        if key not in era5_cache:
            cfile = era5_dir / f"era5_{lat_c:.2f}_{lon_c:.2f}_{year}.json"
            if not cfile.exists():
                continue
            yr_e = _parse_open_meteo_payload(json.loads(cfile.read_text(encoding="utf-8")), 1300.0, source="era5-cache")
            era5_cache[key] = yr_e
            fused_cache[key] = fuse_aemet_with_open_meteo(yr_e, aemet_hist[zid], station_elev_m=float(zones[zid].ref_station["elev_m"]))

        yr_e, yr_f = era5_cache[key], fused_cache[key]
        if d_str not in yr_e.dates:
            continue
        idx = yr_e.dates.index(d_str)
        if idx < 25:
            continue

        def _slice(ser, end_i):
            s_i = max(0, end_i - 28)
            return DailyWeatherSeries(
                dates=ser.dates[s_i : end_i + 1],
                precip_mm=ser.precip_mm[s_i : end_i + 1],
                temp_2m_c=ser.temp_2m_c[s_i : end_i + 1],
                soil_temp_c=ser.soil_temp_c[s_i : end_i + 1],
                soil_moisture=ser.soil_moisture[s_i : end_i + 1],
                wind_kmh=ser.wind_kmh[s_i : end_i + 1],
                et0_mm=ser.et0_mm[s_i : end_i + 1],
                ref_elevation_m=ser.ref_elevation_m,
                source=ser.source,
            )

        ux, uy = wgs84_to_utm30n(rec["lon"], rec["lat"])
        rf, cf = z_eng.grid.xy_to_rowcol(float(ux), float(uy))
        ri, ci = int(np.rint(rf)), int(np.rint(cf))
        solar_key = "solar_early_autumn" if month_num <= 9 else ("solar_late_autumn" if month_num >= 11 else "solar_mid_autumn")

        st = z_eng.static
        st_key = (zid, sp, solar_key)
        if st_key not in static_comp_cache:
            st_res = compute_static_habitat(st, profiles[sp], season_solar_key=solar_key)
            static_comp_cache[st_key] = {
                "full": st_res["static_habitat"],
                "host": st_res["host_score"],
                "elevation": st_res["elev_score"],
                "fcc": st_res["fcc_score"],
                "soil_ph": st_res["ph_score"],
                "twi": st_res["twi_score"],
                "slope": st_res["slope_score"],
                "aspect": st_res["aspect_score"],
            }
        comps = static_comp_cache[st_key]
        st_hab = comps["full"]

        r0, r1 = max(0, ri - 1), min(st_hab.shape[0], ri + 2)
        c0, c1 = max(0, ci - 1), min(st_hab.shape[1], ci + 2)
        h_150 = float(np.max(st_hab[r0:r1, c0:c1]))
        patch_comps = {k: comps[k][r0:r1, c0:c1] for k in STATIC_WEIGHTS}

        ctrl_year_idx = rng.integers(26, len(yr_e.dates), size=8).tolist()
        aut_lo = min(244, len(yr_e.dates) - 2)
        aut_hi = min(334, len(yr_e.dates) - 1)
        ctrl_aut_idx = rng.integers(aut_lo, aut_hi, size=6).tolist() if (9 <= month_num <= 12 and aut_hi > aut_lo + 5) else []

        rr = rng.integers(0, st_hab.shape[0], size=15)
        cc = rng.integers(0, st_hab.shape[1], size=15)
        bg_coords = [(
            float(st["dem"][r, c]), float(st["twi"][r, c]), float(st["fcc_pct"][r, c]),
            float(st["wind_exposure"][r, c]), float(st["soil_sand_pct"][r, c]),
            float(solar_anom_cache[(zid, solar_key)][r, c]), float(st_hab[r, c]),
        ) for r, c in zip(rr, cc)]
        bg_comps = {k: np.array([float(comps[k][r, c]) for r, c in zip(rr, cc)], dtype=np.float64) for k in STATIC_WEIGHTS}

        samples.append({
            "sp": sp, "zid": zid, "year": year, "date": d_str, "month": month_num,
            "dem": float(st["dem"][ri, ci]),
            "twi": float(st["twi"][ri, ci]),
            "fcc": float(st["fcc_pct"][ri, ci]),
            "wind_exp": float(st["wind_exposure"][ri, ci]),
            "sand": float(st["soil_sand_pct"][ri, ci]),
            "solar_anom": float(solar_anom_cache[(zid, solar_key)][ri, ci]),
            "solar_anom_mid": float(solar_anom_cache[(zid, "solar_mid_autumn")][ri, ci]),
            "h_150": h_150,
            "patch_comps": patch_comps,
            "bg_comps": bg_comps,
            "e_pos": _slice(yr_e, idx),
            "e_yr_ctrl": [_slice(yr_e, d) for d in ctrl_year_idx],
            "e_aut_ctrl": [_slice(yr_e, d) for d in ctrl_aut_idx],
            "f_pos": _slice(yr_f, idx),
            "f_yr_ctrl": [_slice(yr_f, d) for d in ctrl_year_idx],
            "f_aut_ctrl": [_slice(yr_f, d) for d in ctrl_aut_idx],
            "bg_coords": bg_coords,
        })

    # 1. Baseline full production model
    tbl_base = _build_dyn_table(samples, profiles, use_fused=True, use_downscaling=True)
    dyn_base, tot_base = _score_dynamic_table(tbl_base)
    m_base_dyn = _eval_dyn_metrics(tbl_base, dyn_base, tot_base)

    h_pos_base = np.array([float(np.max(_recombine_static(s["patch_comps"], None))) for s in samples])
    h_bg_base = np.concatenate([_recombine_static(s["bg_comps"], None) for s in samples])
    spatial_base_auc = round(compute_roc_auc(h_pos_base, h_bg_base), 3)

    baseline = {
        "n_samples": len(samples),
        "spatial_150m_auc": spatial_base_auc,
        **m_base_dyn,
    }
    print(f"Baseline completo (n={len(samples)}): {baseline}")

    # 2. Static Habitat (H) Leave-One-Variable-Out + Standalone ROC-AUC
    # Extract pos dynamic F and bg dynamic F once from full baseline so coupled I = H_ablated * F_base
    role_b = tbl_base["role"]
    f_pos_vec = dyn_base[role_b == 0]
    f_bg_vec = dyn_base[role_b == 1]

    static_ablation = []
    static_labels = {
        "host": "Huésped arbóreo (MFE25)",
        "elevation": "Altitud (MDT05)",
        "fcc": "Cobertura copas FCC (LiDAR)",
        "soil_ph": "pH del suelo (Litología)",
        "twi": "Humedad topográfica (TWI)",
        "slope": "Pendiente del terreno",
        "aspect": "Orientación / Exposición",
    }
    for var_key, var_label in static_labels.items():
        h_pos_ab = np.array([float(np.max(_recombine_static(s["patch_comps"], var_key))) for s in samples])
        h_bg_ab = np.concatenate([_recombine_static(s["bg_comps"], var_key) for s in samples])
        sp_auc = compute_roc_auc(h_pos_ab, h_bg_ab)

        tot_pos_ab = np.clip(h_pos_ab * f_pos_vec, 0.0, 1.0)
        tot_bg_ab = np.clip(h_bg_ab * f_bg_vec, 0.0, 1.0)
        cp_auc = compute_roc_auc(tot_pos_ab, tot_bg_ab)
        fn_pct = float(np.mean(tot_pos_ab < 0.25)) * 100.0

        # Standalone single variable spatial AUC
        solo_pos = np.array([float(np.max(s["patch_comps"][var_key])) for s in samples])
        solo_bg = np.concatenate([s["bg_comps"][var_key] for s in samples])
        solo_auc = compute_roc_auc(solo_pos, solo_bg)

        static_ablation.append({
            "key": var_key,
            "label": var_label,
            "weight": STATIC_WEIGHTS[var_key],
            "gated": var_key in STATIC_GATED,
            "spatial_150m_auc_without": round(sp_auc, 3),
            "delta_spatial_auc": round(sp_auc - baseline["spatial_150m_auc"], 3),
            "coupled_auc_without": round(cp_auc, 3),
            "delta_coupled_auc": round(cp_auc - baseline["coupled_auc"], 3),
            "fn_rate_pct_without": round(fn_pct, 1),
            "delta_fn_pct": round(fn_pct - baseline["fn_rate_pct"], 1),
            "standalone_spatial_auc": round(solo_auc, 3),
        })

    static_ablation.sort(key=lambda r: r["delta_spatial_auc"])

    # 3. Dynamic Variable Leave-One-Out + Standalone ROC-AUC
    dyn_ablation = []
    dyn_labels = {
        "temp_suelo": "Temperatura del suelo (5d)",
        "humedad_suelo": "Humedad edáfica local",
        "lluvia_api25": "Lluvia acumulada (API-25)",
        "choque_termico": "Choque térmico (8–22 d)",
    }
    comp_map = {"temp_suelo": "ts", "humedad_suelo": "ms", "lluvia_api25": "as", "choque_termico": "shock"}
    m0 = role_b == 0
    m2 = role_b == 2
    m3 = role_b == 3
    m4 = role_b == 4

    for var_key, var_label in dyn_labels.items():
        d_ab, t_ab = _score_dynamic_table(tbl_base, drop_var=var_key)
        met = _eval_dyn_metrics(tbl_base, d_ab, t_ab)
        solo_arr = tbl_base[comp_map[var_key]]
        solo_yr = compute_roc_auc(solo_arr[m0], solo_arr[m2])
        solo_aut = compute_roc_auc(solo_arr[m3], solo_arr[m4])
        dyn_ablation.append({
            "key": var_key,
            "label": var_label,
            "weight": DYN_WEIGHTS[var_key],
            "temp_year_auc_without": met["temp_year_auc"],
            "delta_temp_year_auc": round(met["temp_year_auc"] - baseline["temp_year_auc"], 3),
            "temp_aut_auc_without": met["temp_aut_auc"],
            "delta_temp_aut_auc": round(met["temp_aut_auc"] - baseline["temp_aut_auc"], 3),
            "coupled_auc_without": met["coupled_auc"],
            "delta_coupled_auc": round(met["coupled_auc"] - baseline["coupled_auc"], 3),
            "fn_rate_pct_without": met["fn_rate_pct"],
            "delta_fn_pct": round(met["fn_rate_pct"] - baseline["fn_rate_pct"], 1),
            "standalone_temp_year_auc": round(solo_yr, 3),
            "standalone_temp_aut_auc": round(solo_aut, 3),
        })

    # 4. System-Module Ablations (Downscaling 3D, AEMET Fusion, LOYO Calibration, + GPS from calibration study)
    tbl_no_down = _build_dyn_table(samples, profiles, use_fused=True, use_downscaling=False)
    d_nd, t_nd = _score_dynamic_table(tbl_no_down)
    met_nd = _eval_dyn_metrics(tbl_no_down, d_nd, t_nd)

    tbl_no_aemet = _build_dyn_table(samples, profiles, use_fused=False, use_downscaling=True)
    d_na, t_na = _score_dynamic_table(tbl_no_aemet)
    met_na = _eval_dyn_metrics(tbl_no_aemet, d_na, t_na)

    tbl_zs_nocal = _build_dyn_table(
        samples, profiles, use_fused=True, use_downscaling=True,
        lambda_decay=0.065, interception_max=2.4, lag_window=(9, 21),
        rain_trig_min=12.0, rain_trig_span=28.0, frost_min_c=2.0,
    )
    d_nc, t_nc = _score_dynamic_table(
        tbl_zs_nocal, api_floor=1e-6, shock_base=0.25,
        w_dyn={"temp_suelo": 0.32, "humedad_suelo": 0.28, "lluvia_api25": 0.22, "choque_termico": 0.18},
    )
    met_nc = _eval_dyn_metrics(tbl_zs_nocal, d_nc, t_nc)

    cal_study = json.loads((DATA_DIR / "validation" / "calibration_and_gps_study.json").read_text(encoding="utf-8"))
    lc = cal_study["gps_learning_curve"]
    gps_n0 = lc["roc_auc_mean"][0]
    gps_n64 = lc["roc_auc_mean"][-1]
    gps_niche64 = lc["roc_auc_niche_only_gt350m"][-1]

    module_ablation = [
        {
            "key": "sin_downscaling_3d",
            "label": "Sin Downscaling microclimático 3D",
            "description": "Desactiva gradiente térmico (-0,65 °C/100m), insolación 3D, ganancia orográfica, interceptación y TWI edáfico.",
            **met_nd,
            "delta_temp_year_auc": round(met_nd["temp_year_auc"] - baseline["temp_year_auc"], 3),
            "delta_temp_aut_auc": round(met_nd["temp_aut_auc"] - baseline["temp_aut_auc"], 3),
            "delta_coupled_auc": round(met_nd["coupled_auc"] - baseline["coupled_auc"], 3),
            "delta_fn_pct": round(met_nd["fn_rate_pct"] - baseline["fn_rate_pct"], 1),
        },
        {
            "key": "sin_aemet_fusion",
            "label": "Sin Fusión AEMET (solo ERA5-Land)",
            "description": "Sustituye los 12.766 días de pluviómetros reales de montaña AEMET por reanálisis grueso ERA5-Land (~9 km).",
            **met_na,
            "delta_temp_year_auc": round(met_na["temp_year_auc"] - baseline["temp_year_auc"], 3),
            "delta_temp_aut_auc": round(met_na["temp_aut_auc"] - baseline["temp_aut_auc"], 3),
            "delta_coupled_auc": round(met_na["coupled_auc"] - baseline["coupled_auc"], 3),
            "delta_fn_pct": round(met_na["fn_rate_pct"] - baseline["fn_rate_pct"], 1),
        },
        {
            "key": "sin_calibracion_loyo",
            "label": "Sin Calibración LOYO (pesos literatura)",
            "description": "Revierte los umbrales de choque térmico, decaimiento hídrico y piso API a valores iniciales sin ajuste.",
            **met_nc,
            "delta_temp_year_auc": round(met_nc["temp_year_auc"] - baseline["temp_year_auc"], 3),
            "delta_temp_aut_auc": round(met_nc["temp_aut_auc"] - baseline["temp_aut_auc"], 3),
            "delta_coupled_auc": round(met_nc["coupled_auc"] - baseline["coupled_auc"], 3),
            "delta_fn_pct": round(met_nc["fn_rate_pct"] - baseline["fn_rate_pct"], 1),
        },
        {
            "key": "sin_gps_bayesiano",
            "label": "Sin Aprendizaje Bayesiano GPS (N=64 -> N=0)",
            "description": "Evalúa citas no vistas (50 splits Monte Carlo) sin actualización bayesiana privada ni memoria local de micelio.",
            "unseen_roc_auc_with_n64": gps_n64,
            "unseen_roc_auc_without_n0": gps_n0,
            "unseen_niche_only_n64": gps_niche64,
            "delta_unseen_auc": round(gps_n0 - gps_n64, 3),
        },
    ]

    print("\n--- STATIC H ABLATIONS (ordered by importance) ---")
    for r in static_ablation:
        print(f"  {r['label']:32s} | without Sp={r['spatial_150m_auc_without']:.3f} ({r['delta_spatial_auc']:+.3f}) | "
              f"Coupled={r['coupled_auc_without']:.3f} ({r['delta_coupled_auc']:+.3f}) | FN={r['fn_rate_pct_without']:.1f}% | solo={r['standalone_spatial_auc']:.3f}")

    print("\n--- DYNAMIC F ABLATIONS ---")
    for r in dyn_ablation:
        print(f"  {r['label']:32s} | without Yr={r['temp_year_auc_without']:.3f} ({r['delta_temp_year_auc']:+.3f}) | "
              f"Aut={r['temp_aut_auc_without']:.3f} ({r['delta_temp_aut_auc']:+.3f}) | FN={r['fn_rate_pct_without']:.1f}% | solo_yr={r['standalone_temp_year_auc']:.3f} solo_aut={r['standalone_temp_aut_auc']:.3f}")

    print("\n--- SYSTEM MODULE ABLATIONS ---")
    for r in module_ablation:
        print(f"  {r['label']}: {r}")

    out = {
        "baseline": baseline,
        "static_ablation": static_ablation,
        "dynamic_ablation": dyn_ablation,
        "module_ablation": module_ablation,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    out_path = DATA_DIR / "validation" / "ablation_study.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {out_path} in {out['elapsed_s']}s")


if __name__ == "__main__":
    main()

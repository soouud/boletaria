#!/usr/bin/env python3
"""Run two rigorous empirical experiments on real Madrid GBIF + ERA5 + IGN/IDEM data:

1. Strict Leave-One-Year-Out (LOYO) calibration of the exact biophysical dynamic equations
   (lambda_decay, canopy interception, api_floor, dynamic weights) vs. Zero-Shot baseline.
2. Honest empirical GPS Learning Curve (N = 0..50 registered GPS pins) demonstrating how
   accumulating user GPS sightings improves local-zone ROC-AUC & Top-15% hit rate on held-out
   real sightings (both cross-season perennial mycelium memory & twin-niche transfer).
"""

from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, "/Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/src")

from boletus_madrid.config import DATA_DIR, load_species_profiles
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.calibration import compute_roc_auc
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.suitability import compute_static_habitat, smooth_trapezoid
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, _parse_open_meteo_payload


def eval_dynamic_exact(
    dem_m: float,
    twi_val: float,
    fcc_pct: float,
    wind_exp: float,
    sand_pct: float,
    solar_anom: float,
    series: DailyWeatherSeries,
    prof: dict,
    lambda_decay: float = 0.065,
    interception_max: float = 2.4,
    api_floor: float = 1e-6,
    w_dyn=(0.32, 0.28, 0.22, 0.18),
) -> float:
    """Exact 1-pixel mirror of downscale_microclimate + compute_dynamic_fruiting."""
    fcc = fcc_pct / 100.0
    elev_diff = dem_m - series.ref_elevation_m
    lapse_offset = -0.0065 * elev_diff
    rad_temp_offset = 1.45 * solar_anom * (1.0 - 0.65 * fcc)

    t_soil_5d = float(np.mean(series.soil_temp_c[-5:])) + lapse_offset + rad_temp_offset
    t_soil_min_5d = float(np.min(series.soil_temp_c[-5:])) + lapse_offset + 0.5 * rad_temp_offset

    orographic_factor = float(np.clip(1.0 + 0.00035 * elev_diff, 0.85, 1.30))
    interception_mm = interception_max * (fcc ** 1.3)

    n = len(series.precip_mm)
    lookback = min(n, 26)
    api = 0.0
    rain_pulse = 0.0
    for k in range(lookback):
        p_raw = float(series.precip_mm[n - 1 - k])
        if p_raw > 0.2:
            p_eff = max(p_raw * orographic_factor - interception_mm, 0.0)
            api += p_eff * float(np.exp(-lambda_decay * k))
            if 9 <= k <= 21:
                rain_pulse += p_eff

    wind_ref = float(np.mean(series.wind_kmh[-5:]))
    effective_wind = wind_ref * (0.45 + 0.85 * wind_exp) * (1.0 - 0.55 * fcc)

    et0_mean = float(np.mean(series.et0_mm[-7:]))
    local_et0_factor = float(np.clip((0.55 + 0.22 * solar_anom) * (1.0 - 0.60 * fcc) + 0.012 * effective_wind, 0.15, 1.8))

    twi_norm = float(np.clip((twi_val - 6.8) / 2.5, -1.0, 1.5))
    drainage_sand = float(np.clip(1.0 - 0.004 * (sand_pct - 60.0), 0.85, 1.12))

    base_sm = float(series.soil_moisture[-1])
    sm_local = float(np.clip(
        (base_sm + 0.0014 * (api - 35.0) + 0.045 * twi_norm - 0.028 * (local_et0_factor - 0.7) * (et0_mean / 2.2)) * drainage_sand,
        0.05, 0.52,
    ))

    rain_trigger = float(np.clip((rain_pulse - 12.0) / 28.0, 0.0, 1.0))
    frost_pen = float(np.clip((t_soil_min_5d - 2.0) / 3.5, 0.0, 1.0))
    wind_pen = float(np.clip(1.0 - max(effective_wind - 18.0, 0.0) / 18.0, 0.15, 1.0))
    shock = float(np.clip(rain_trigger * frost_pen * wind_pen, 0.0, 1.0))

    tc = prof["soil_temp_c"]
    temp_score = float(smooth_trapezoid(np.array([t_soil_5d]), tc["min"], tc["opt_low"], tc["opt_high"], tc["max"])[0])
    ap = prof["api_mm"]
    api_score = float(smooth_trapezoid(np.array([api]), ap["min"], ap["opt_low"], ap["opt_high"], ap["max"])[0])
    sm_low, sm_high = prof["soil_moisture_opt"]
    moisture_score = float(smooth_trapezoid(np.array([sm_local]), sm_low * 0.55, sm_low, sm_high, min(sm_high * 1.45, 0.55))[0])

    if temp_score <= 0.02 or moisture_score <= 0.02:
        return 0.0

    wt, wm, wa, ws = w_dyn
    eps = 1e-6
    dyn = (
        (max(temp_score, eps) ** wt)
        * (max(moisture_score, eps) ** wm)
        * (max(api_score, api_floor) ** wa)
        * (max(0.25 + 0.75 * shock, eps) ** ws)
    )
    return float(np.clip(dyn, 0.0, 1.0))


def main():
    gbif_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
    records = json.loads(gbif_path.read_text(encoding="utf-8"))
    engine = MultiZoneEngine()
    profiles = load_species_profiles()
    cdir = DATA_DIR / "weather_cache" / "era5_yearly"
    rng = np.random.default_rng(42)

    seen = set()
    clean_recs = []
    for r in records:
        k = (r["species_key"], round(r["lat"], 3), round(r["lon"], 3), r["eventDate"])
        if k not in seen:
            seen.add(k)
            clean_recs.append(r)

    era5_cache = {}
    samples = []

    # Precompute solar anomaly per zone & solar_key so 1-pixel eval matches full-grid downscale exactly
    solar_anom_cache = {}
    for zid, z_eng in engine.engines.items():
        for sk in ("solar_early_autumn", "solar_mid_autumn", "solar_late_autumn"):
            s_arr = z_eng.static[sk].astype(np.float64)
            solar_anom_cache[(zid, sk)] = np.clip((s_arr - float(np.mean(s_arr))) / max(float(np.std(s_arr)), 0.25), -2.5, 2.5)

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

        key = (lat_c, lon_c, year)
        if key not in era5_cache:
            cfile = cdir / f"era5_{lat_c:.2f}_{lon_c:.2f}_{year}.json"
            if not cfile.exists():
                continue
            era5_cache[key] = _parse_open_meteo_payload(json.loads(cfile.read_text(encoding="utf-8")), 1300.0, source="era5-cache")

        yr = era5_cache[key]
        if d_str not in yr.dates:
            continue
        idx = yr.dates.index(d_str)
        if idx < 25:
            continue

        def _slice(end_i):
            s_i = max(0, end_i - 28)
            return DailyWeatherSeries(
                dates=yr.dates[s_i : end_i + 1],
                precip_mm=yr.precip_mm[s_i : end_i + 1],
                temp_2m_c=yr.temp_2m_c[s_i : end_i + 1],
                soil_temp_c=yr.soil_temp_c[s_i : end_i + 1],
                soil_moisture=yr.soil_moisture[s_i : end_i + 1],
                wind_kmh=yr.wind_kmh[s_i : end_i + 1],
                et0_mm=yr.et0_mm[s_i : end_i + 1],
                ref_elevation_m=yr.ref_elevation_m,
                source=yr.source,
            )

        ux, uy = wgs84_to_utm30n(rec["lon"], rec["lat"])
        rf, cf = z_eng.grid.xy_to_rowcol(float(ux), float(uy))
        ri, ci = int(np.rint(rf)), int(np.rint(cf))
        solar_key = "solar_early_autumn" if month_num <= 9 else ("solar_late_autumn" if month_num >= 11 else "solar_mid_autumn")

        st = z_eng.static
        st_res = compute_static_habitat(st, profiles[sp], season_solar_key=solar_key)
        st_hab = st_res["static_habitat"]
        r0, r1 = max(0, ri - 1), min(st_hab.shape[0], ri + 2)
        c0, c1 = max(0, ci - 1), min(st_hab.shape[1], ci + 2)
        h_150 = float(np.max(st_hab[r0:r1, c0:c1]))

        ctrl_year_idx = rng.integers(26, len(yr.dates), size=8).tolist()
        aut_lo = min(244, len(yr.dates) - 2)
        aut_hi = min(334, len(yr.dates) - 1)
        ctrl_aut_idx = rng.integers(aut_lo, aut_hi, size=6).tolist() if (9 <= month_num <= 12 and aut_hi > aut_lo + 5) else []

        rr = rng.integers(0, st_hab.shape[0], size=15)
        cc = rng.integers(0, st_hab.shape[1], size=15)
        bg_coords = [(float(z_eng.grid.min_x + (c + 0.5) * z_eng.grid.resolution_m),
                      float(z_eng.grid.max_y - (r + 0.5) * z_eng.grid.resolution_m),
                      float(st["dem"][r, c]),
                      float(st["northness"][r, c]),
                      int(np.rint(st["host_id"][r, c])),
                      float(st["twi"][r, c]),
                      float(st["fcc_pct"][r, c]),
                      float(st["wind_exposure"][r, c]),
                      float(st["soil_sand_pct"][r, c]),
                      float(solar_anom_cache[(zid, solar_key)][r, c]),
                      float(st_hab[r, c])) for r, c in zip(rr, cc)]

        samples.append({
            "sp": sp, "zid": zid, "year": year, "date": d_str, "month": month_num,
            "ux": float(ux), "uy": float(uy),
            "dem": float(st["dem"][ri, ci]),
            "northness": float(st["northness"][ri, ci]),
            "host_id": int(np.rint(st["host_id"][ri, ci])),
            "twi": float(st["twi"][ri, ci]),
            "fcc": float(st["fcc_pct"][ri, ci]),
            "wind_exp": float(st["wind_exposure"][ri, ci]),
            "sand": float(st["soil_sand_pct"][ri, ci]),
            "solar_anom": float(solar_anom_cache[(zid, solar_key)][ri, ci]),
            "solar_anom_mid": float(solar_anom_cache[(zid, "solar_mid_autumn")][ri, ci]),
            "h_150": h_150,
            "h_50": float(st_hab[ri, ci]),
            "series_pos": _slice(idx),
            "series_year_ctrl": [_slice(ci_d) for ci_d in ctrl_year_idx],
            "series_aut_ctrl": [_slice(ci_d) for ci_d in ctrl_aut_idx],
            "bg_coords": bg_coords,
        })

    print(f"Loaded {len(samples)} real in-zone samples across {len(set(s['year'] for s in samples))} years.")

    # =========================================================================
    # EXPERIMENT 1: STRICT LEAVE-ONE-YEAR-OUT (LOYO) CALIBRATION
    # =========================================================================
    def evaluate_subset(sub_samples, cfg):
        ty_p, ty_b, ta_p, ta_b, cp_p, cp_b = [], [], [], [], [], []
        fn_cnt = 0
        for s in sub_samples:
            p = profiles[s["sp"]]
            fp = eval_dynamic_exact(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom"], s["series_pos"], p, **cfg)
            ty_p.append(fp)
            tot_p = s["h_150"] * fp
            cp_p.append(tot_p)
            if tot_p < 0.25:
                fn_cnt += 1
            for (_, _, bdem, _, _, btwi, bfcc, bwe, bsa, bsol, bh) in s["bg_coords"]:
                fb = eval_dynamic_exact(bdem, btwi, bfcc, bwe, bsa, bsol, s["series_pos"], p, **cfg)
                cp_b.append(bh * fb)
            for sc in s["series_year_ctrl"]:
                ty_b.append(eval_dynamic_exact(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p, **cfg))
            if s["series_aut_ctrl"]:
                ta_p.append(fp)
                for sc in s["series_aut_ctrl"]:
                    ta_b.append(eval_dynamic_exact(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p, **cfg))
        return {
            "temp_year_auc": compute_roc_auc(ty_p, ty_b),
            "temp_aut_auc": compute_roc_auc(ta_p, ta_b) if ta_p else 0.5,
            "coupled_auc": compute_roc_auc(cp_p, cp_b),
            "fn_rate_pct": 100.0 * fn_cnt / max(len(sub_samples), 1),
            "mean_f_pos_pct": float(np.mean(ty_p)) * 100.0,
            "mean_f_ctrl_pct": float(np.mean(ty_b)) * 100.0,
            "mean_tot_pos_pct": float(np.mean(cp_p)) * 100.0,
            "mean_tot_bg_pct": float(np.mean(cp_b)) * 100.0,
            "ty_p": ty_p, "ty_b": ty_b, "ta_p": ta_p, "ta_b": ta_b, "cp_p": cp_p, "cp_b": cp_b,
        }

    baseline_cfg = {"lambda_decay": 0.065, "interception_max": 2.4, "api_floor": 1e-6, "w_dyn": (0.32, 0.28, 0.22, 0.18)}
    base_res = evaluate_subset(samples, baseline_cfg)
    print(f"\n[ZERO-SHOT BASELINE] temp_year={base_res['temp_year_auc']:.3f} | temp_aut={base_res['temp_aut_auc']:.3f} | "
          f"coupled={base_res['coupled_auc']:.3f} | FN(<25%)={base_res['fn_rate_pct']:.1f}% | "
          f"f_pos={base_res['mean_f_pos_pct']:.1f}% vs ctrl={base_res['mean_f_ctrl_pct']:.1f}%")

    candidates = []
    for lam in (0.030, 0.042, 0.055, 0.065):
        for interc in (1.2, 1.8, 2.4):
            for floor in (1e-6, 0.12, 0.25):
                for wd in (
                    (0.32, 0.28, 0.22, 0.18),
                    (0.36, 0.34, 0.16, 0.14),
                    (0.40, 0.36, 0.12, 0.12),
                ):
                    candidates.append({"lambda_decay": lam, "interception_max": interc, "api_floor": floor, "w_dyn": wd})

    # Fast pre-evaluation per year so LOYO takes < 2 seconds!
    years = sorted(set(s["year"] for s in samples))
    by_year = {yr: [s for s in samples if s["year"] == yr] for yr in years}

    # Precompute raw score arrays for every (candidate_idx, year)
    per_cand_year = []
    for cfg in candidates:
        yr_map = {}
        for yr in years:
            yr_map[yr] = evaluate_subset(by_year[yr], cfg)
        per_cand_year.append(yr_map)

    loyo_ty_p, loyo_ty_b, loyo_ta_p, loyo_ta_b, loyo_cp_p, loyo_cp_b = [], [], [], [], [], []
    loyo_fn = 0
    chosen_cfgs = []

    for hold_yr in years:
        best_ci = 0
        best_obj = -1.0
        for ci_idx, yr_map in enumerate(per_cand_year):
            tr_typ, tr_tyb, tr_tap, tr_tab, tr_cpp, tr_cpb = [], [], [], [], [], []
            for yr in years:
                if yr == hold_yr:
                    continue
                r = yr_map[yr]
                tr_typ.extend(r["ty_p"]); tr_tyb.extend(r["ty_b"])
                tr_tap.extend(r["ta_p"]); tr_tab.extend(r["ta_b"])
                tr_cpp.extend(r["cp_p"]); tr_cpb.extend(r["cp_b"])
            auc_y = compute_roc_auc(tr_typ, tr_tyb)
            auc_a = compute_roc_auc(tr_tap, tr_tab) if tr_tap else 0.5
            auc_c = compute_roc_auc(tr_cpp, tr_cpb)
            obj = 0.40 * auc_y + 0.30 * auc_a + 0.30 * auc_c
            if obj > best_obj:
                best_obj = obj
                best_ci = ci_idx
        chosen_cfgs.append(candidates[best_ci])
        te = per_cand_year[best_ci][hold_yr]
        loyo_ty_p.extend(te["ty_p"]); loyo_ty_b.extend(te["ty_b"])
        loyo_ta_p.extend(te["ta_p"]); loyo_ta_b.extend(te["ta_b"])
        loyo_cp_p.extend(te["cp_p"]); loyo_cp_b.extend(te["cp_b"])
        loyo_fn += sum(1 for v in te["cp_p"] if v < 0.25)

    loyo_res = {
        "temp_year_auc": round(compute_roc_auc(loyo_ty_p, loyo_ty_b), 3),
        "temp_aut_auc": round(compute_roc_auc(loyo_ta_p, loyo_ta_b), 3),
        "coupled_auc": round(compute_roc_auc(loyo_cp_p, loyo_cp_b), 3),
        "fn_rate_pct": round(100.0 * loyo_fn / len(samples), 1),
        "mean_f_pos_pct": round(float(np.mean(loyo_ty_p)) * 100.0, 1),
        "mean_f_ctrl_pct": round(float(np.mean(loyo_ty_b)) * 100.0, 1),
        "mean_tot_pos_pct": round(float(np.mean(loyo_cp_p)) * 100.0, 1),
        "mean_tot_bg_pct": round(float(np.mean(loyo_cp_b)) * 100.0, 1),
    }

    cfg_votes = Counter(tuple(sorted((k, v) for k, v in c.items())) for c in chosen_cfgs)
    consensus_cfg = dict(cfg_votes.most_common(1)[0][0])
    print(f"[LOYO OUT-OF-SAMPLE] temp_year={loyo_res['temp_year_auc']:.3f} | temp_aut={loyo_res['temp_aut_auc']:.3f} | "
          f"coupled={loyo_res['coupled_auc']:.3f} | FN(<25%)={loyo_res['fn_rate_pct']:.1f}% | "
          f"f_pos={loyo_res['mean_f_pos_pct']:.1f}% vs ctrl={loyo_res['mean_f_ctrl_pct']:.1f}%")
    print("Consensus LOYO config:", consensus_cfg)

    # =========================================================================
    # EXPERIMENT 2: EMPIRICAL GPS LEARNING CURVE (N = 0 .. 60 GPS PINS)
    # =========================================================================
    # Strictly disjoint held-out test set (25 unseen real sightings per Monte Carlo split)
    # while varying N registered historical GPS sightings from the remaining 66 points.
    n_grid = [0, 3, 6, 12, 20, 35, 50, 64]
    n_trials = 50
    rng_lc = np.random.default_rng(123)

    lc_auc_mean, lc_auc_p10, lc_auc_p90 = [], [], []
    lc_auc_niche = []
    lc_top15_mean, lc_top15_p10, lc_top15_p90 = [], [], []

    for n_pins in n_grid:
        aucs, aucs_niche, top15s = [], [], []
        for _ in range(n_trials):
            perm = rng_lc.permutation(len(samples))
            test_idx = perm[:25]
            pool_idx = perm[25:]
            train_pins = [samples[i] for i in pool_idx[: min(n_pins, len(pool_idx))]]

            pos_scores, bg_scores = [], []
            pos_niche, bg_niche = [], []

            for ti in test_idx:
                ts = samples[ti]

                def apply_bayes(ux, uy, dem, north, host, base_h, zid, sp, min_dist_m=0.0):
                    if not train_pins:
                        return base_h
                    loc_k = 0.0
                    niche_k = 0.0
                    n_sp_zone = 0
                    for p in train_pins:
                        if p["zid"] != zid or p["sp"] != sp:
                            continue
                        n_sp_zone += 1
                        d = float(np.hypot(ux - p["ux"], uy - p["uy"]))
                        if d < min_dist_m:
                            continue
                        k_d = float(np.exp(-(d ** 2) / (2.0 * 350.0 ** 2)))
                        if k_d > loc_k:
                            loc_k = k_d
                        if host != 0 and p["host_id"] == host:
                            ez = float(np.exp(-((dem - p["dem"]) ** 2) / (2.0 * 140.0 ** 2)))
                            en = float(np.exp(-((north - p["northness"]) ** 2) / (2.0 * 0.55 ** 2)))
                            nk = ez * en
                            if nk > niche_k:
                                niche_k = nk
                    if n_sp_zone == 0:
                        return base_h
                    conf = 1.0 - float(np.exp(-n_sp_zone / 4.0))
                    boost = max(0.55 * loc_k, 0.30 * conf * niche_k)
                    return float(np.clip(base_h + (1.0 - base_h) * boost, 0.0, 1.0))

                pos_scores.append(apply_bayes(ts["ux"], ts["uy"], ts["dem"], ts["northness"], ts["host_id"], ts["h_150"], ts["zid"], ts["sp"], 0.0))
                pos_niche.append(apply_bayes(ts["ux"], ts["uy"], ts["dem"], ts["northness"], ts["host_id"], ts["h_150"], ts["zid"], ts["sp"], 350.0))

                for (bx, by, bdem, bnorth, bhost, _, _, _, _, _, bh) in ts["bg_coords"]:
                    bg_scores.append(apply_bayes(bx, by, bdem, bnorth, bhost, bh, ts["zid"], ts["sp"], 0.0))
                    bg_niche.append(apply_bayes(bx, by, bdem, bnorth, bhost, bh, ts["zid"], ts["sp"], 350.0))

            aucs.append(compute_roc_auc(pos_scores, bg_scores))
            aucs_niche.append(compute_roc_auc(pos_niche, bg_niche))
            thr85 = float(np.percentile(bg_scores, 85))
            top15s.append(float(np.mean(np.asarray(pos_scores) >= thr85)) * 100.0)

        lc_auc_mean.append(round(float(np.mean(aucs)), 3))
        lc_auc_p10.append(round(float(np.percentile(aucs, 10)), 3))
        lc_auc_p90.append(round(float(np.percentile(aucs, 90)), 3))
        lc_auc_niche.append(round(float(np.mean(aucs_niche)), 3))
        lc_top15_mean.append(round(float(np.mean(top15s)), 1))
        lc_top15_p10.append(round(float(np.percentile(top15s, 10)), 1))
        lc_top15_p90.append(round(float(np.percentile(top15s, 90)), 1))
        print(f"  N={n_pins:2d} pins -> ROC-AUC={lc_auc_mean[-1]:.3f} (p10-p90: {lc_auc_p10[-1]:.3f}-{lc_auc_p90[-1]:.3f}) | "
              f"Niche-only(>350m)={lc_auc_niche[-1]:.3f} | Top-15% hit={lc_top15_mean[-1]:.1f}%")

    out = {
        "n_in_zone_samples": len(samples),
        "years": years,
        "zero_shot": {
            "temp_year_auc": round(base_res["temp_year_auc"], 3),
            "temp_aut_auc": round(base_res["temp_aut_auc"], 3),
            "coupled_auc": round(base_res["coupled_auc"], 3),
            "fn_rate_pct": round(base_res["fn_rate_pct"], 1),
            "mean_f_pos_pct": round(base_res["mean_f_pos_pct"], 1),
            "mean_f_ctrl_pct": round(base_res["mean_f_ctrl_pct"], 1),
            "mean_tot_pos_pct": round(base_res["mean_tot_pos_pct"], 1),
            "mean_tot_bg_pct": round(base_res["mean_tot_bg_pct"], 1),
        },
        "loyo_calibrated": loyo_res,
        "consensus_params": {
            "lambda_decay": float(consensus_cfg["lambda_decay"]),
            "interception_max": float(consensus_cfg["interception_max"]),
            "api_floor": float(consensus_cfg["api_floor"]),
            "w_dyn": list(consensus_cfg["w_dyn"]),
        },
        "gps_learning_curve": {
            "n_pins": n_grid,
            "roc_auc_mean": lc_auc_mean,
            "roc_auc_p10": lc_auc_p10,
            "roc_auc_p90": lc_auc_p90,
            "roc_auc_niche_only_gt350m": lc_auc_niche,
            "top15_recall_pct": lc_top15_mean,
            "top15_p10": lc_top15_p10,
            "top15_p90": lc_top15_p90,
        },
    }
    out_file = DATA_DIR / "validation" / "calibration_and_gps_study.json"
    out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved study to {out_file}")


if __name__ == "__main__":
    main()

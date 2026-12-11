#!/usr/bin/env python3
"""Fast vectorized audit of ERA5 vs. real AEMET (2011-2026) bias and strict LOYO thermal-shock recalibration."""

from collections import Counter
import json
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0, "/Users/acorrochanon/.gemini/antigravity/scratch/boletus-madrid/src")

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.model.calibration import compute_roc_auc
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.suitability import compute_static_habitat, smooth_trapezoid
from boletus_madrid.weather.aemet import fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, _parse_open_meteo_payload


def precompute_feature_table(
    samples,
    profiles,
    use_fused: bool,
    lambda_decay: float,
    interception_max: float,
    lag_windows,
):
    """Precompute exact microclimate scalars for every (sample, role) so LOYO grid runs in ~1 second."""
    pos_k = "f_pos" if use_fused else "e_pos"
    yr_k = "f_yr_ctrl" if use_fused else "e_yr_ctrl"
    aut_k = "f_aut_ctrl" if use_fused else "e_aut_ctrl"

    rows = []

    def extract_one(dem, twi, fcc_pct, wind_exp, sand_pct, solar_anom, ser: DailyWeatherSeries, prof: dict):
        fcc = fcc_pct / 100.0
        elev_diff = dem - ser.ref_elevation_m
        lapse_offset = -0.0065 * elev_diff
        rad_off = 1.45 * solar_anom * (1.0 - 0.65 * fcc)

        t_soil_5d = float(np.mean(ser.soil_temp_c[-5:])) + lapse_offset + rad_off
        t_soil_min_5d = float(np.min(ser.soil_temp_c[-5:])) + lapse_offset + 0.5 * rad_off
        orog = float(np.clip(1.0 + 0.00035 * elev_diff, 0.85, 1.30))
        interc = interception_max * (fcc ** 1.3)

        n = len(ser.precip_mm)
        lb = min(n, 26)
        p_rev = ser.precip_mm[n - 1 : n - lb - 1 : -1] if n > lb else ser.precip_mm[::-1]
        k_arr = np.arange(len(p_rev), dtype=np.float64)
        p_eff = np.where(p_rev > 0.2, np.maximum(p_rev * orog - interc, 0.0), 0.0)
        api = float(np.sum(p_eff * np.exp(-lambda_decay * k_arr)))

        pulses = {}
        for lw in lag_windows:
            mask = (k_arr >= lw[0]) & (k_arr <= lw[1])
            pulses[lw] = float(np.sum(p_eff[mask]))

        wind_ref = float(np.mean(ser.wind_kmh[-5:]))
        eff_wind = wind_ref * (0.45 + 0.85 * wind_exp) * (1.0 - 0.55 * fcc)
        et0_mean = float(np.mean(ser.et0_mm[-7:]))
        local_et0 = float(np.clip((0.55 + 0.22 * solar_anom) * (1.0 - 0.60 * fcc) + 0.012 * eff_wind, 0.15, 1.8))
        twi_norm = float(np.clip((twi - 6.8) / 2.5, -1.0, 1.5))
        sand_f = float(np.clip(1.0 - 0.004 * (sand_pct - 60.0), 0.85, 1.12))
        sm_local = float(np.clip(
            (float(ser.soil_moisture[-1]) + 0.0014 * (api - 35.0) + 0.045 * twi_norm - 0.028 * (local_et0 - 0.7) * (et0_mean / 2.2)) * sand_f,
            0.05, 0.52,
        ))
        wind_pen = float(np.clip(1.0 - max(eff_wind - 18.0, 0.0) / 18.0, 0.15, 1.0))

        tc = prof["soil_temp_c"]
        ts = float(smooth_trapezoid(np.array([t_soil_5d]), tc["min"], tc["opt_low"], tc["opt_high"], tc["max"])[0])
        ap = prof["api_mm"]
        as_ = float(smooth_trapezoid(np.array([api]), ap["min"], ap["opt_low"], ap["opt_high"], ap["max"])[0])
        sm_lo, sm_hi = prof["soil_moisture_opt"]
        ms = float(smooth_trapezoid(np.array([sm_local]), sm_lo * 0.55, sm_lo, sm_hi, min(sm_hi * 1.45, 0.55))[0])

        return ts, ms, as_, t_soil_min_5d, wind_pen, pulses

    # Pack into compact numpy arrays grouped by role
    data = {
        "year": [], "role": [], "h": [], "ts": [], "ms": [], "as": [], "tmin5": [], "wpen": [],
    }
    for lw in lag_windows:
        data[f"pulse_{lw}"] = []

    for s in samples:
        p = profiles[s["sp"]]
        yr = s["year"]
        # 1. Presence point (role=0)
        ts, ms, as_, tmin5, wpen, pulses = extract_one(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom"], s[pos_k], p)
        data["year"].append(yr); data["role"].append(0); data["h"].append(s["h_150"])
        data["ts"].append(ts); data["ms"].append(ms); data["as"].append(as_); data["tmin5"].append(tmin5); data["wpen"].append(wpen)
        for lw in lag_windows:
            data[f"pulse_{lw}"].append(pulses[lw])
        if s[aut_k]:
            # Duplicate tag for autumn presence (role=3)
            data["year"].append(yr); data["role"].append(3); data["h"].append(s["h_150"])
            data["ts"].append(ts); data["ms"].append(ms); data["as"].append(as_); data["tmin5"].append(tmin5); data["wpen"].append(wpen)
            for lw in lag_windows:
                data[f"pulse_{lw}"].append(pulses[lw])

        # 2. Spatial background pixels on sighting date (role=1)
        for (bdem, btwi, bfcc, bwe, bsa, bsol, bh) in s["bg_coords"]:
            ts, ms, as_, tmin5, wpen, pulses = extract_one(bdem, btwi, bfcc, bwe, bsa, bsol, s[pos_k], p)
            data["year"].append(yr); data["role"].append(1); data["h"].append(bh)
            data["ts"].append(ts); data["ms"].append(ms); data["as"].append(as_); data["tmin5"].append(tmin5); data["wpen"].append(wpen)
            for lw in lag_windows:
                data[f"pulse_{lw}"].append(pulses[lw])

        # 3. Full-year control dates on sighting pixel (role=2)
        for sc in s[yr_k]:
            ts, ms, as_, tmin5, wpen, pulses = extract_one(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p)
            data["year"].append(yr); data["role"].append(2); data["h"].append(s["h_150"])
            data["ts"].append(ts); data["ms"].append(ms); data["as"].append(as_); data["tmin5"].append(tmin5); data["wpen"].append(wpen)
            for lw in lag_windows:
                data[f"pulse_{lw}"].append(pulses[lw])

        # 4. Autumn control dates on sighting pixel (role=4)
        for sc in s[aut_k]:
            ts, ms, as_, tmin5, wpen, pulses = extract_one(s["dem"], s["twi"], s["fcc"], s["wind_exp"], s["sand"], s["solar_anom_mid"], sc, p)
            data["year"].append(yr); data["role"].append(4); data["h"].append(s["h_150"])
            data["ts"].append(ts); data["ms"].append(ms); data["as"].append(as_); data["tmin5"].append(tmin5); data["wpen"].append(wpen)
            for lw in lag_windows:
                data[f"pulse_{lw}"].append(pulses[lw])

    return {k: np.asarray(v) for k, v in data.items()}


def score_vectorized(tbl, api_floor, lag_window, rain_trig_min, rain_trig_span, frost_min_c, shock_base, w_dyn):
    ts = tbl["ts"]
    ms = tbl["ms"]
    as_ = tbl["as"]
    pulse = tbl[f"pulse_{lag_window}"]
    rain_trig = np.clip((pulse - rain_trig_min) / max(rain_trig_span, 1.0), 0.0, 1.0)
    frost_pen = np.clip((tbl["tmin5"] - frost_min_c) / 3.5, 0.0, 1.0)
    shock = np.clip(rain_trig * frost_pen * tbl["wpen"], 0.0, 1.0)

    wt, wm, wa, ws = w_dyn
    eps = 1e-6
    dyn = (
        (np.maximum(ts, eps) ** wt)
        * (np.maximum(ms, eps) ** wm)
        * (np.maximum(as_, api_floor) ** wa)
        * (np.maximum(shock_base + (1.0 - shock_base) * shock, eps) ** ws)
    )
    dyn = np.where((ts <= 0.02) | (ms <= 0.02), 0.0, np.clip(dyn, 0.0, 1.0))
    tot = np.clip(tbl["h"] * dyn, 0.0, 1.0)
    return dyn, tot


def metrics_from_arrays(tbl, dyn, tot, mask=None):
    role = tbl["role"]
    if mask is None:
        mask = np.ones(len(role), dtype=bool)
    m0 = mask & (role == 0)
    m1 = mask & (role == 1)
    m2 = mask & (role == 2)
    m3 = mask & (role == 3)
    m4 = mask & (role == 4)
    return {
        "temp_year_auc": round(compute_roc_auc(dyn[m0], dyn[m2]), 3) if np.any(m0) else 0.5,
        "temp_aut_auc": round(compute_roc_auc(dyn[m3], dyn[m4]), 3) if np.any(m3) else 0.5,
        "coupled_auc": round(compute_roc_auc(tot[m0], tot[m1]), 3) if np.any(m0) else 0.5,
        "fn_rate_pct": round(float(np.mean(tot[m0] < 0.25)) * 100.0, 1) if np.any(m0) else 0.0,
        "mean_f_pos_pct": round(float(np.mean(dyn[m0])) * 100.0, 1) if np.any(m0) else 0.0,
        "mean_f_ctrl_pct": round(float(np.mean(dyn[m2])) * 100.0, 1) if np.any(m2) else 0.0,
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

    # 1. Orographic bias audit across matched station-days
    bias_audit = {}
    for zid, zcfg in zones.items():
        b = zcfg.bbox_wgs84
        lat_c = round(0.5 * (b.min_lat + b.max_lat), 2)
        lon_c = round(0.5 * (b.min_lon + b.max_lon), 2)
        arecs = aemet_hist[zid]
        matched_days = 0
        sum_aemet, sum_era5 = 0.0, 0.0
        aut_aemet, aut_era5, aut_days = 0.0, 0.0, 0
        t_diffs = []
        for ef in sorted(era5_dir.glob(f"era5_{lat_c:.2f}_{lon_c:.2f}_*.json")):
            yr_ser = _parse_open_meteo_payload(json.loads(ef.read_text(encoding="utf-8")), zcfg.ref_station["elev_m"], source="era5")
            for d_str, p_e, t_e in zip(yr_ser.dates, yr_ser.precip_mm, yr_ser.temp_2m_c):
                arec = arecs.get(d_str)
                if not arec:
                    continue
                if "precip_mm" in arec:
                    matched_days += 1
                    sum_aemet += arec["precip_mm"]
                    sum_era5 += float(p_e)
                    if 9 <= int(d_str[5:7]) <= 11:
                        aut_days += 1
                        aut_aemet += arec["precip_mm"]
                        aut_era5 += float(p_e)
                if "temp_2m_c" in arec:
                    t_diffs.append(arec["temp_2m_c"] - float(t_e))
        bias_audit[zid] = {
            "station": f"{zcfg.ref_station['name']} ({zcfg.ref_station['idema']})",
            "elev_m": zcfg.ref_station["elev_m"],
            "aemet_days_total": len(arecs),
            "matched_rain_days": matched_days,
            "aemet_rain_sum_mm": round(sum_aemet, 1),
            "era5_rain_sum_mm": round(sum_era5, 1),
            "ratio_aemet_over_era5": round(sum_aemet / max(sum_era5, 1e-6), 3) if matched_days else None,
            "autumn_ratio_aemet_over_era5": round(aut_aemet / max(aut_era5, 1e-6), 3) if aut_days else None,
            "mean_temp_bias_aemet_minus_era5_c": round(float(np.mean(t_diffs)), 2) if t_diffs else None,
        }

    # 2. Build aligned 91 real GBIF samples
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
    samples = []
    aemet_cov = 0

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
            st_elev = float(zones[zid].ref_station["elev_m"])
            fused_cache[key] = fuse_aemet_with_open_meteo(yr_e, aemet_hist[zid], station_elev_m=st_elev)

        yr_e, yr_f = era5_cache[key], fused_cache[key]
        if d_str not in yr_e.dates:
            continue
        idx = yr_e.dates.index(d_str)
        if idx < 25:
            continue

        win_dates = yr_e.dates[max(0, idx - 25) : idx + 1]
        if sum(1 for wd in win_dates if "precip_mm" in aemet_hist[zid].get(wd, {})) >= 20:
            aemet_cov += 1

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
        st_res = compute_static_habitat(st, profiles[sp], season_solar_key=solar_key)
        st_hab = st_res["static_habitat"]
        r0, r1 = max(0, ri - 1), min(st_hab.shape[0], ri + 2)
        c0, c1 = max(0, ci - 1), min(st_hab.shape[1], ci + 2)
        h_150 = float(np.max(st_hab[r0:r1, c0:c1]))

        ctrl_year_idx = rng.integers(26, len(yr_e.dates), size=8).tolist()
        aut_lo = min(244, len(yr_e.dates) - 2)
        aut_hi = min(334, len(yr_e.dates) - 1)
        ctrl_aut_idx = rng.integers(aut_lo, aut_hi, size=6).tolist() if (9 <= month_num <= 12 and aut_hi > aut_lo + 5) else []

        rr = rng.integers(0, st_hab.shape[0], size=15)
        cc = rng.integers(0, st_hab.shape[1], size=15)
        bg_coords = [(float(st["dem"][r, c]), float(st["twi"][r, c]), float(st["fcc_pct"][r, c]),
                      float(st["wind_exposure"][r, c]), float(st["soil_sand_pct"][r, c]),
                      float(solar_anom_cache[(zid, solar_key)][r, c]), float(st_hab[r, c])) for r, c in zip(rr, cc)]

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
            "e_pos": _slice(yr_e, idx),
            "e_yr_ctrl": [_slice(yr_e, d) for d in ctrl_year_idx],
            "e_aut_ctrl": [_slice(yr_e, d) for d in ctrl_aut_idx],
            "f_pos": _slice(yr_f, idx),
            "f_yr_ctrl": [_slice(yr_f, d) for d in ctrl_year_idx],
            "f_aut_ctrl": [_slice(yr_f, d) for d in ctrl_aut_idx],
            "bg_coords": bg_coords,
        })

    lag_windows = [(6, 20), (8, 22), (9, 21), (10, 25)]
    tbl_zs_era5 = precompute_feature_table(samples, profiles, False, 0.065, 2.4, [(9, 21)])
    tbl_cal_era5 = precompute_feature_table(samples, profiles, False, 0.030, 1.2, lag_windows)
    tbl_cal_aemet = precompute_feature_table(samples, profiles, True, 0.030, 1.2, lag_windows)

    d_zs, t_zs = score_vectorized(tbl_zs_era5, 1e-6, (9, 21), 12.0, 28.0, 2.0, 0.25, (0.32, 0.28, 0.22, 0.18))
    r_zs = metrics_from_arrays(tbl_zs_era5, d_zs, t_zs)

    d_eb, t_eb = score_vectorized(tbl_cal_era5, 0.12, (9, 21), 12.0, 28.0, 2.0, 0.25, (0.40, 0.36, 0.12, 0.12))
    r_eb = metrics_from_arrays(tbl_cal_era5, d_eb, t_eb)

    d_ac, t_ac = score_vectorized(tbl_cal_aemet, 0.12, (9, 21), 12.0, 28.0, 2.0, 0.25, (0.40, 0.36, 0.12, 0.12))
    r_ac = metrics_from_arrays(tbl_cal_aemet, d_ac, t_ac)

    print(f"Cobertura AEMET (>=20/26 d en ventana): {aemet_cov}/{len(samples)} ({100*aemet_cov/len(samples):.1f}%)")
    print(f"[A] Zero-Shot ERA5-only:    {r_zs}")
    print(f"[B] LOYO ERA5-only:         {r_eb}")
    print(f"[C] AEMET+ERA5 (prev cfg):  {r_ac}")

    # Vectorized LOYO over 288 thermal-shock parameter candidates!
    cands = []
    for lw in lag_windows:
        for r_min in (4.0, 8.0, 14.0, 20.0):
            for r_span in (20.0, 35.0):
                for fr_min in (0.5, 1.5, 2.5):
                    for s_base in (0.15, 0.25):
                        for wd in (
                            (0.40, 0.36, 0.12, 0.12),
                            (0.36, 0.30, 0.16, 0.18),
                            (0.34, 0.26, 0.18, 0.22),
                        ):
                            cands.append((lw, r_min, r_span, fr_min, s_base, wd))

    cand_dyn = []
    cand_tot = []
    for c in cands:
        dy, to = score_vectorized(tbl_cal_aemet, 0.12, *c)
        cand_dyn.append(dy)
        cand_tot.append(to)

    years = sorted(set(s["year"] for s in samples))
    yr_arr = tbl_cal_aemet["year"]
    role_arr = tbl_cal_aemet["role"]

    out_dyn = np.zeros_like(yr_arr, dtype=np.float64)
    out_tot = np.zeros_like(yr_arr, dtype=np.float64)
    chosen = []

    for hold_yr in years:
        tr_m = yr_arr != hold_yr
        te_m = yr_arr == hold_yr
        m0 = tr_m & (role_arr == 0)
        m1 = tr_m & (role_arr == 1)
        m2 = tr_m & (role_arr == 2)
        m3 = tr_m & (role_arr == 3)
        m4 = tr_m & (role_arr == 4)

        best_i, best_obj = 0, -1.0
        for ci in range(len(cands)):
            dy, to = cand_dyn[ci], cand_tot[ci]
            ay = compute_roc_auc(dy[m0], dy[m2])
            aa = compute_roc_auc(dy[m3], dy[m4]) if np.any(m3) else 0.5
            ac = compute_roc_auc(to[m0], to[m1])
            obj = 0.35 * ay + 0.40 * aa + 0.25 * ac
            if obj > best_obj:
                best_obj = obj
                best_i = ci
        chosen.append(cands[best_i])
        out_dyn[te_m] = cand_dyn[best_i][te_m]
        out_tot[te_m] = cand_tot[best_i][te_m]

    r_loyo_aemet = metrics_from_arrays(tbl_cal_aemet, out_dyn, out_tot)
    best_c = Counter(chosen).most_common(1)[0][0]
    print(f"[D] AEMET+ERA5 LOYO shock:  {r_loyo_aemet}")
    print(f"Consensus thermal-shock params (in {time.perf_counter()-t0:.1f}s): "
          f"lag={best_c[0]}, rain_min={best_c[1]}, rain_span={best_c[2]}, frost_min={best_c[3]}, shock_base={best_c[4]}, w_dyn={best_c[5]}")

    # Also inspect raw empirical rain pulse (9..21d) on real GBIF sightings with AEMET vs ERA5!
    m0_all = (tbl_cal_aemet["role"] == 0)
    aemet_pulses = tbl_cal_aemet["pulse_(9, 21)"][m0_all]
    era5_pulses = tbl_cal_era5["pulse_(9, 21)"][m0_all]
    print(f"Pulso lluvia real (días 9–21 previos a citas GBIF): AEMET mediana={np.median(aemet_pulses):.1f} mm (media {np.mean(aemet_pulses):.1f}) "
          f"vs ERA5 mediana={np.median(era5_pulses):.1f} mm (media {np.mean(era5_pulses):.1f})")

    out = {
        "n_samples": len(samples),
        "aemet_window_coverage_n": aemet_cov,
        "aemet_window_coverage_pct": round(100.0 * aemet_cov / len(samples), 1),
        "rain_pulse_9_21d_on_gbif": {
            "aemet_median_mm": round(float(np.median(aemet_pulses)), 1),
            "aemet_mean_mm": round(float(np.mean(aemet_pulses)), 1),
            "era5_median_mm": round(float(np.median(era5_pulses)), 1),
            "era5_mean_mm": round(float(np.mean(era5_pulses)), 1),
        },
        "orographic_bias_audit": bias_audit,
        "comparison": {
            "A_zero_shot_era5": r_zs,
            "B_loyo_era5": r_eb,
            "C_aemet_fused_prev_cfg": r_ac,
            "D_aemet_fused_loyo_shock": r_loyo_aemet,
        },
        "consensus_thermal_shock_params": {
            "lag_window": list(best_c[0]),
            "rain_trig_min": float(best_c[1]),
            "rain_trig_span": float(best_c[2]),
            "frost_min_c": float(best_c[3]),
            "shock_base": float(best_c[4]),
            "w_dyn": list(best_c[5]),
        },
    }
    out_file = DATA_DIR / "validation" / "aemet_thermal_shock_study.json"
    out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()

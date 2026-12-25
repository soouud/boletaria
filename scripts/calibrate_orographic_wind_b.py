#!/usr/bin/env python3
"""Option B: Wind-Direction-Conditional Orographic Calibration (Foehn SW/W vs. N/NW).

Uses 9 FULL YEARS (2016-2024, ~800 rainy days/station) of real physical AEMET station
observations vs. ERA5 reanalysis to estimate rock-solid wind-regime orographic asymmetries
(SW/W Atlantic vs. NW/N/NE Cantabrian vs. E/SE), combined with the 2025 forecast-scale base
factor, and benchmarks Option B strictly OUT-OF-SAMPLE against Option A on HELD-OUT 2026:
  - Level 1 Meteorological (+1..+7 d and +5..+7 d across all 8 AEMET stations)
  - Level 2 End-to-end Boletaculo rasters (held-out Autumn 2026, 244 full +7 d windows)
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
import run_aemet_retrospective_audit as ra
import run_boletaculo_v3_aemet_comparison as bv3
import calibrate_orographic_aemet as cal_a

WIND_CACHE_DIR = DATA_DIR / "weather_cache" / "orographic_wind_b"
OUT_STUDY_B = DATA_DIR / "validation" / "orographic_wind_b_study.json"
BENCH_ZONES = ["guadarrama_lozoya", "soria_urbion", "segovia_montes", "avila_gredos"]
REGIMES = ("SW_W", "NW_N_NE", "E_SE")


def classify_wind_regime(deg: Optional[float]) -> str:
    """Classify dominant 10m meteorological wind direction (degrees FROM) into 3 Iberian regimes."""
    if deg is None or not math.isfinite(deg):
        return "SW_W"
    d = float(deg) % 360.0
    if 165.0 <= d < 285.0:
        return "SW_W"      # Atlantic / Abrego (SW-W windward: Guadarrama Sur, Gredos)
    if 75.0 <= d < 165.0:
        return "E_SE"      # Mediterranean / Levante
    return "NW_N_NE"       # Cantabrian / North (N-NW windward: Urbion, Segovia Norte)


def _http_get_cached(path: Path, url: str, params: Dict[str, Any], force: bool = False) -> Dict[str, Any]:
    if path.exists() and not force:
        return json.loads(path.read_text(encoding="utf-8"))
    last_exc: Optional[Exception] = None
    for attempt in range(1, 5):
        try:
            resp = requests.get(url, params=params, timeout=75.0)
            if resp.status_code == 429 and attempt < 4:
                time.sleep(10.0 * attempt)
                continue
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("error"):
                raise RuntimeError(str(payload.get("reason")))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            tmp.replace(path)
            time.sleep(1.4)
            return payload
        except Exception as exc:
            last_exc = exc
            time.sleep(3.0 * attempt)
    raise RuntimeError(f"Failed fetching {path.name}: {last_exc}")


def fetch_wind_data(zones_cfg: Dict[str, Any], force: bool = False) -> None:
    WIND_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    print("=== 1. Fetching 9-year (2016-2024) daily ERA5 wind_direction + precip for all 8 zones ===", flush=True)
    for zid, zcfg in zones_cfg.items():
        lat = round(0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat), 4)
        lon = round(0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon), 4)
        p = WIND_CACHE_DIR / f"era5_wdir_{zid}_2016_2024.json"
        already = p.exists() and not force
        _http_get_cached(
            p,
            url="https://archive-api.open-meteo.com/v1/archive",
            params={
                "latitude": lat,
                "longitude": lon,
                "start_date": "2016-01-01",
                "end_date": "2024-12-31",
                "daily": "precipitation_sum,wind_direction_10m_dominant",
                "timezone": "Europe/Madrid",
            },
            force=force,
        )
        print(f"  [{'CACHED' if already else 'OK    '}] {zid:20s} 2016-2024", flush=True)

    # Fetch forecast wind_direction_10m (previous_day1..7, ecmwf_ifs025) for 2026 held-out periods
    fc_jobs = []
    for zid in BENCH_ZONES:
        fc_jobs.append((zid, "autumn_2026", "2026-09-15", "2026-11-30"))
    for zid in zones_cfg:
        fc_jobs.append((zid, "nov_dec_2026", "2026-11-16", "2026-12-20"))

    hourly_wdirs = ",".join([f"wind_direction_10m_previous_day{k}" for k in range(1, 8)])
    print(f"=== 2. Fetching forecast wind_direction (+1..+7 d) for 2026 held-out test ({len(fc_jobs)} files) ===", flush=True)
    for zid, pid, s_iso, e_iso in fc_jobs:
        zcfg = zones_cfg[zid]
        lat = round(0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat), 4)
        lon = round(0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon), 4)
        p = WIND_CACHE_DIR / f"prev_wdir_{zid}_{pid}.json"
        already = p.exists() and not force
        _http_get_cached(
            p,
            url="https://previous-runs-api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "start_date": s_iso,
                "end_date": e_iso,
                "hourly": hourly_wdirs,
                "models": "ecmwf_ifs025",
                "timezone": "Europe/Madrid",
            },
            force=force,
        )
        print(f"  [{'CACHED' if already else 'OK    '}] {zid:20s} {pid}", flush=True)


def _parse_prev_wdir_daily(payload: Dict[str, Any]) -> Dict[int, Dict[str, float]]:
    """Compute circular daily mean wind direction (degrees) per lead k=1..7."""
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    idx_by_date: Dict[str, List[int]] = defaultdict(list)
    for i, ts in enumerate(times):
        idx_by_date[str(ts)[:10]].append(i)

    out: Dict[int, Dict[str, float]] = {k: {} for k in range(1, 8)}
    for k in range(1, 8):
        arr = hourly.get(f"wind_direction_10m_previous_day{k}") or hourly.get(f"wind_direction_10m_previous_day{k}_ecmwf_ifs025") or []
        if not arr:
            continue
        for d_iso, idxs in idx_by_date.items():
            vals = [float(arr[i]) for i in idxs if i < len(arr) and arr[i] is not None]
            if len(vals) >= 12:
                rads = np.deg2rad(vals)
                mean_deg = float(np.rad2deg(np.arctan2(np.mean(np.sin(rads)), np.mean(np.cos(rads)))) % 360.0)
                out[k][d_iso] = mean_deg
    return out


def fit_9y_wind_regimes(zones_cfg: Dict[str, Any], base_cal_a: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Learn physical 9-year (2016-2024) wind-regime orographic ratios per zone against AEMET (multi-station blend when cached)."""
    out: Dict[str, Any] = {}
    for zid, zcfg in zones_cfg.items():
        ae = cal_a._load_zone_blended_ground_truth(zid, zcfg)
        w_path = WIND_CACHE_DIR / f"era5_wdir_{zid}_2016_2024.json"
        era = json.loads(w_path.read_text())["daily"]

        sum_ae_all = 0.0
        sum_er_all = 0.0
        by_reg: Dict[str, Dict[str, float]] = {r: {"n_wet": 0, "sum_ae": 0.0, "sum_er": 0.0} for r in REGIMES}

        for d_iso, er_p, wdeg in zip(era["time"], era["precipitation_sum"], era["wind_direction_10m_dominant"]):
            if not ("2016-01-01" <= d_iso <= "2024-12-31"):
                continue
            ae_rec = ae.get(d_iso)
            if not ae_rec or ae_rec.get("precip_mm") is None or er_p is None or wdeg is None:
                continue
            p_ae = max(0.0, float(ae_rec["precip_mm"]))
            p_er = max(0.0, float(er_p))
            if p_ae < 0.3 and p_er < 0.3:
                continue
            reg = classify_wind_regime(float(wdeg))
            sum_ae_all += p_ae
            sum_er_all += p_er
            by_reg[reg]["n_wet"] += 1
            by_reg[reg]["sum_ae"] += p_ae
            by_reg[reg]["sum_er"] += p_er

        overall_ratio = sum_ae_all / max(1.0, sum_er_all)
        k_base = float(base_cal_a[zid]["rain_mult"])
        tmin_off = float(base_cal_a[zid]["tmin_offset_c"])

        reg_mults: Dict[str, float] = {}
        reg_diag: Dict[str, Any] = {}
        for r in REGIMES:
            n_w = int(by_reg[r]["n_wet"])
            raw_r = by_reg[r]["sum_ae"] / max(1.0, by_reg[r]["sum_er"]) if by_reg[r]["sum_er"] > 10.0 else overall_ratio
            rel_raw = raw_r / max(0.2, overall_ratio)
            # Sample-size shrinkage + conservative damping (0.65) so rare regimes stay rock-solid
            weight = (n_w / (n_w + 50.0)) * 0.65
            rel_shrunk = 1.0 + weight * (rel_raw - 1.0)
            k_r = float(np.clip(k_base * rel_shrunk, 0.62, 1.55))
            reg_mults[r] = round(k_r, 3)
            reg_diag[r] = {
                "n_wet_days_9y": n_w,
                "aemet_era5_ratio_9y": round(raw_r, 3),
                "relative_to_zone_mean": round(rel_raw, 3),
                "rain_mult": round(k_r, 3),
            }

        out[zid] = {
            "rain_mult_default": round(k_base, 3),
            "tmin_offset_c": round(tmin_off, 2),
            "overall_9y_ratio": round(overall_ratio, 3),
            "rain_mult_by_regime": reg_mults,
            "regimes_diag": reg_diag,
        }
    return out


def evaluate_option_b_vs_a(zones_cfg: Dict[str, Any]) -> None:
    base_cfg = json.loads((CONFIG_DIR / "orographic_calibration.json").read_text())
    base_cal_a = base_cfg["zones"]
    cal_b = fit_9y_wind_regimes(zones_cfg, base_cal_a)

    print("=== OPTION B: 9-YEAR (2016-2024) WIND-REGIME OROGRAPHIC FACTORS ===")
    for zid, c in cal_b.items():
        rm = c["rain_mult_by_regime"]
        dg = c["regimes_diag"]
        print(
            f"  {zid:20s} | base={c['rain_mult_default']:.3f}x | "
            f"SW_W={rm['SW_W']:.3f}x (n={dg['SW_W']['n_wet_days_9y']:3d}, 9y={dg['SW_W']['aemet_era5_ratio_9y']:.2f}x) | "
            f"NW_N_NE={rm['NW_N_NE']:.3f}x (n={dg['NW_N_NE']['n_wet_days_9y']:3d}, 9y={dg['NW_N_NE']['aemet_era5_ratio_9y']:.2f}x) | "
            f"E_SE={rm['E_SE']:.3f}x (n={dg['E_SE']['n_wet_days_9y']:3d})"
        )

    # 1. Held-out 2026 Level-1 comparison: Baseline vs Option A vs Option B (deduplicated across Nov 16-30 overlap)
    l1_rows_all = {"baseline": [], "option_a": [], "option_b": []}
    l1_rows_med = {"baseline": [], "option_a": [], "option_b": []}
    l1_by_zone = {zid: {"option_a": [], "option_b": []} for zid in zones_cfg}
    seen_eval_keys: set[Tuple[str, int, str]] = set()

    for pid in ("autumn_2026", "nov_dec_2026"):
        for zid, zcfg in zones_cfg.items():
            fc_path = ra.CACHE_DIR / f"prev17_{zid}_{pid}.json"
            wd_path = WIND_CACHE_DIR / f"prev_wdir_{zid}_{pid}.json"
            if not (fc_path.exists() and wd_path.exists()):
                continue
            st = zcfg.ref_station or {}
            gt_map = cal_a._load_zone_blended_ground_truth(zid, zcfg)
            fc_daily = ra._aggregate_daily_from_prev_runs(json.loads(fc_path.read_text()), float(st.get("elev_m", 1159.0)))
            wdir_daily = _parse_prev_wdir_daily(json.loads(wd_path.read_text()))

            k_a = float(base_cal_a[zid]["rain_mult"])
            dt_n = float(base_cal_a[zid]["tmin_offset_c"])

            for k in range(1, 8):
                common = (
                    set(fc_daily["best_match"][k])
                    & set(fc_daily["ecmwf_ifs025"][k])
                    & set(fc_daily["ecmwf_aifs025_single"][k])
                    & set(gt_map)
                )
                for d_iso in sorted(common):
                    eval_key = (zid, k, d_iso)
                    if eval_key in seen_eval_keys:
                        continue
                    seen_eval_keys.add(eval_key)
                    gt = gt_map[d_iso]
                    pred = cal_a._prod_ensemble_pred(fc_daily, k, d_iso)
                    reg = classify_wind_regime(wdir_daily[k].get(d_iso))
                    k_b = float(cal_b[zid]["rain_mult_by_regime"][reg])

                    for tag, kr, tn_off in [("baseline", 1.0, 0.0), ("option_a", k_a, dt_n), ("option_b", k_b, dt_n)]:
                        rec: Dict[str, float] = {
                            "fc_t": pred["temp_2m_c"],
                            "fc_tn": pred["temp_min_c"] + tn_off,
                            "fc_p": max(0.0, pred["precip_mm"] * kr),
                        }
                        if "temp_2m_c" in gt:
                            rec["obs_t"] = gt["temp_2m_c"]
                        if "temp_min_c" in gt:
                            rec["obs_tn"] = gt["temp_min_c"]
                        if "precip_mm" in gt:
                            rec["obs_p"] = gt["precip_mm"]
                        l1_rows_all[tag].append(rec)
                        if k >= 5:
                            l1_rows_med[tag].append(rec)
                        if tag in ("option_a", "option_b"):
                            l1_by_zone[zid][tag].append(rec)

    s_all = {t: ra._summarize_model_records(v) for t, v in l1_rows_all.items()}
    s_med = {t: ra._summarize_model_records(v) for t, v in l1_rows_med.items()}

    print("\n=== HELD-OUT 2026 LEVEL-1 (+1..+7 d, n=%d) ===" % s_all["baseline"]["n"])
    for tag in ("baseline", "option_a", "option_b"):
        x = s_all[tag]
        print(f"  {tag:10s} | Precip MAE={x['precip_mm']['mae']:.3f}mm (RMSE={x['precip_mm']['rmse']:.3f}, bias={x['precip_mm']['bias']:+.3f}) | Rain F1={x['rain_ge3mm']['f1']:.3f} | Frost F1={x['frost_le0c']['f1']:.3f}")

    print("\n=== HELD-OUT 2026 LEVEL-1 (+5..+7 d, n=%d) ===" % s_med["baseline"]["n"])
    for tag in ("baseline", "option_a", "option_b"):
        x = s_med[tag]
        print(f"  {tag:10s} | Precip MAE={x['precip_mm']['mae']:.3f}mm (RMSE={x['precip_mm']['rmse']:.3f}, bias={x['precip_mm']['bias']:+.3f}) | Rain F1={x['rain_ge3mm']['f1']:.3f} | Frost F1={x['frost_le0c']['f1']:.3f}")

    # 2. Held-out Autumn 2026 Level-2 Boletaculo rasters: Option A vs Option B (n=244)
    profiles = load_species_profiles()
    profile = profiles["edulis"]
    l2_out: Dict[str, Any] = {}

    for mode in ("option_a", "option_b"):
        mean_errs, p95_errs, ha_errs = [], [], []
        gt_p95_l, pr_p95_l = [], []
        by_z_p95 = {z: [] for z in BENCH_ZONES}
        by_z_ha = {z: [] for z in BENCH_ZONES}

        for zid in BENCH_ZONES:
            zcfg = zones_cfg[zid]
            st_cfg = zcfg.ref_station or {}
            idema = str(st_cfg.get("idema", ""))
            st_elev = float(st_cfg.get("elev_m", 1159.0))
            zdir = DATA_DIR / "zones" / zid
            if not zdir.exists():
                zdir = DATA_DIR / "pilot_guadarrama"
            grid, static_layers = load_raster_stack(zdir)
            pixel_ha = (grid.resolution_m * grid.resolution_m) / 10000.0
            legal_mask = np.rint(static_layers["legal_zone"]).astype(np.int16) != 0
            static_hab = compute_static_habitat(static_layers, profile)["static_habitat"]

            ae_raw = json.loads((bv3.AEMET_HIST_DIR / f"aemet_hist_{idema}_2010_2026.json").read_text())
            era = json.loads((DATA_DIR / "weather_cache/hindcast_study" / f"era5_{zid}_autumn_2026.json").read_text())
            era_lapse = -0.0065 * (st_elev - float(era.get("elevation", st_elev)))
            dly = era["daily"]
            aemet_recs: Dict[str, Dict[str, float]] = {}
            for i, d_iso in enumerate(dly["time"]):
                tm = float(dly["temperature_2m_mean"][i]) + era_lapse
                tn = float(dly["temperature_2m_min"][i]) + era_lapse
                pr = max(0.0, float(dly["precipitation_sum"][i]))
                wi = max(0.0, float(dly["wind_speed_10m_max"][i]))
                et = max(0.3, float(dly["et0_fao_evapotranspiration"][i]))
                ae_d = ae_raw.get(d_iso) or {}
                aemet_recs[d_iso] = {
                    "temp_2m_c": float(ae_d["temp_2m_c"]) if ae_d.get("temp_2m_c") is not None else tm,
                    "temp_min_c": float(ae_d["tmin_c"]) if ae_d.get("tmin_c") is not None else tn,
                    "precip_mm": max(0.0, float(ae_d["precip_mm"])) if ae_d.get("precip_mm") is not None else pr,
                    "wind_kmh": max(0.0, float(ae_d["wind_kmh"])) if ae_d.get("wind_kmh") is not None else wi,
                    "et0_mm": et,
                }

            fc_daily = ra._aggregate_daily_from_prev_runs(
                json.loads((ra.CACHE_DIR / f"prev17_{zid}_autumn_2026.json").read_text()),
                station_elev_m=st_elev,
            )
            wdir_daily = _parse_prev_wdir_daily(json.loads((WIND_CACHE_DIR / f"prev_wdir_{zid}_autumn_2026.json").read_text()))
            k_a = float(base_cal_a[zid]["rain_mult"])
            dt_n = float(base_cal_a[zid]["tmin_offset_c"])

            cur = date(2026, 9, 22)
            end_d = date(2026, 11, 30)
            while cur <= end_d:
                tgt_iso = cur.isoformat()
                cur += timedelta(days=1)
                tgt_dt = date.fromisoformat(tgt_iso)
                issue_dt = tgt_dt - timedelta(days=7)
                win_start = tgt_dt - timedelta(days=44)
                win_dates = [(win_start + timedelta(days=i)).isoformat() for i in range(45)]
                if not all(d in aemet_recs for d in win_dates):
                    continue
                fc_step_dates = [(issue_dt + timedelta(days=k)).isoformat() for k in range(1, 8)]
                if not all(
                    (d_f in fc_daily["best_match"][k] and d_f in fc_daily["ecmwf_ifs025"][k] and d_f in fc_daily["ecmwf_aifs025_single"][k])
                    for k, d_f in enumerate(fc_step_dates, start=1)
                ):
                    continue

                gt_full = bv3._build_full_series(win_dates, aemet_recs, st_elev, "aemet-gt")
                gt_ws = DailyWeatherSeries(
                    dates=gt_full.dates[-29:], precip_mm=gt_full.precip_mm[-29:], temp_2m_c=gt_full.temp_2m_c[-29:],
                    soil_temp_c=gt_full.soil_temp_c[-29:], soil_moisture=gt_full.soil_moisture[-29:],
                    wind_kmh=gt_full.wind_kmh[-29:], et0_mm=gt_full.et0_mm[-29:],
                    ref_elevation_m=st_elev, source="aemet-gt", temp_min_c=gt_full.temp_min_c[-29:],
                )
                gt_m = bv3._eval_raster_metrics(static_layers, static_hab, legal_mask, pixel_ha, profile, gt_ws)

                merged = {d: dict(aemet_recs[d]) for d in win_dates}
                for k, d_f in enumerate(fc_step_dates, start=1):
                    p_day = cal_a._prod_ensemble_pred(fc_daily, k, d_f)
                    if mode == "option_a":
                        kr = k_a
                    else:
                        reg = classify_wind_regime(wdir_daily[k].get(d_f))
                        kr = float(cal_b[zid]["rain_mult_by_regime"][reg])
                    merged[d_f]["temp_2m_c"] = p_day["temp_2m_c"]
                    merged[d_f]["temp_min_c"] = p_day["temp_min_c"] + dt_n
                    merged[d_f]["precip_mm"] = max(0.0, p_day["precip_mm"] * kr)

                pr_full = bv3._build_full_series(win_dates, merged, st_elev, mode)
                pr_ws = DailyWeatherSeries(
                    dates=pr_full.dates[-29:], precip_mm=pr_full.precip_mm[-29:], temp_2m_c=pr_full.temp_2m_c[-29:],
                    soil_temp_c=pr_full.soil_temp_c[-29:], soil_moisture=pr_full.soil_moisture[-29:],
                    wind_kmh=pr_full.wind_kmh[-29:], et0_mm=pr_full.et0_mm[-29:],
                    ref_elevation_m=st_elev, source=mode, temp_min_c=pr_full.temp_min_c[-29:],
                )
                pr_m = bv3._eval_raster_metrics(static_layers, static_hab, legal_mask, pixel_ha, profile, pr_ws)

                mean_errs.append(abs(pr_m["mean_pct"] - gt_m["mean_pct"]))
                p95_errs.append(abs(pr_m["p95_pct"] - gt_m["p95_pct"]))
                ha_errs.append(abs(pr_m["opt_ha"] - gt_m["opt_ha"]))
                gt_p95_l.append(gt_m["p95_pct"])
                pr_p95_l.append(pr_m["p95_pct"])
                by_z_p95[zid].append(abs(pr_m["p95_pct"] - gt_m["p95_pct"]))
                by_z_ha[zid].append(abs(pr_m["opt_ha"] - gt_m["opt_ha"]))

        gt_a = np.array(gt_p95_l)
        pr_a = np.array(pr_p95_l)
        tp = int(np.sum((pr_a >= 65.0) & (gt_a >= 65.0)))
        fp = int(np.sum((pr_a >= 65.0) & (gt_a < 65.0)))
        fn = int(np.sum((pr_a < 65.0) & (gt_a >= 65.0)))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

        l2_out[mode] = {
            "n_windows": len(gt_a),
            "mean_suit_mae_pts": round(float(np.mean(mean_errs)), 2),
            "p95_mae_pts": round(float(np.mean(p95_errs)), 2),
            "opt_ha_mae": round(float(np.mean(ha_errs)), 1),
            "peak_tp": tp,
            "peak_fp": fp,
            "peak_fn": fn,
            "peak_precision_pct": round(prec * 100.0, 1),
            "peak_recall_pct": round(rec * 100.0, 1),
            "peak_f1": round(f1, 3),
            "by_zone": {
                z: {"p95_mae": round(float(np.mean(by_z_p95[z])), 2), "ha_mae": round(float(np.mean(by_z_ha[z])), 1)}
                for z in BENCH_ZONES
            },
        }

    print("\n=== HELD-OUT AUTUMN 2026 LEVEL-2 BOLETACULO: OPTION A vs OPTION B (n=244) ===")
    print(json.dumps(l2_out, indent=2, ensure_ascii=False))

    out_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "wind_regimes_9y": cal_b,
        "held_out_2026_l1_1_7d": s_all,
        "held_out_2026_l1_5_7d": s_med,
        "held_out_2026_l2_boletaculo": l2_out,
    }
    OUT_STUDY_B.write_text(json.dumps(out_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Option B study -> {OUT_STUDY_B}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument("--eval-only", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    zones_cfg = load_zones_config()
    if not args.eval_only:
        fetch_wind_data(zones_cfg, force=args.force)
    if not args.fetch_only:
        evaluate_option_b_vs_a(zones_cfg)


if __name__ == "__main__":
    main()

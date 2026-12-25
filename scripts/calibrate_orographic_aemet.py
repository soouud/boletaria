#!/usr/bin/env python3
"""Out-of-sample Orographic Rain & Nocturnal T_min Bias Calibration (Train: Autumn 2025 -> Test: 2026).

Calibrates per-zone conservative (shrunk & bounded) forecast adjustments strictly on Autumn 2025
against physical AEMET stations, then validates strictly OUT-OF-SAMPLE on:
  1) Level 1 Meteorological skill on 2026 (autumn_2026 + nov_dec_2026 vs. physical AEMET stations)
  2) Level 2 End-to-end Boletaculo raster skill on held-out Autumn 2026 (244 full +7 d windows)

Writes validated calibration parameters to `config/orographic_calibration.json` and full study
metrics to `data/validation/orographic_calibration_study.json`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.aemet import blend_station_days
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
import run_aemet_retrospective_audit as ra
import run_boletaculo_v3_aemet_comparison as bv3

OUT_CONFIG = CONFIG_DIR / "orographic_calibration.json"
OUT_STUDY = DATA_DIR / "validation" / "orographic_calibration_study.json"
BENCH_ZONES = ["guadarrama_lozoya", "soria_urbion", "segovia_montes", "avila_gredos"]


def _prod_ensemble_pred(fc_daily: Dict[str, Any], k: int, d_iso: str) -> Dict[str, float]:
    bm = fc_daily["best_match"][k][d_iso]
    ifs = fc_daily["ecmwf_ifs025"][k][d_iso]
    aifs = fc_daily["ecmwf_aifs025_single"][k][d_iso]
    em_t = 0.60 * ifs["temp_2m_c"] + 0.40 * aifs["temp_2m_c"]
    em_tn = 0.75 * ifs["temp_min_c"] + 0.25 * aifs["temp_min_c"]
    em_p = 0.25 * ifs["precip_mm"] + 0.75 * aifs["precip_mm"]
    if k <= 3:
        return {"temp_2m_c": bm["temp_2m_c"], "temp_min_c": bm["temp_min_c"], "precip_mm": bm["precip_mm"]}
    if k == 4:
        return {
            "temp_2m_c": 0.75 * bm["temp_2m_c"] + 0.25 * em_t,
            "temp_min_c": 0.75 * bm["temp_min_c"] + 0.25 * em_tn,
            "precip_mm": 0.75 * bm["precip_mm"] + 0.25 * em_p,
        }
    return {"temp_2m_c": em_t, "temp_min_c": em_tn, "precip_mm": em_p}


def _load_zone_blended_ground_truth(zid: str, zcfg: Any) -> Dict[str, Dict[str, float]]:
    """Load multi-station AEMET blend ground truth when historical files exist, else single ref_station."""
    st = zcfg.ref_station or {}
    ref_idema = str(st.get("idema", ""))
    ref_elev = float(st.get("elev_m", 1159.0))
    stations = getattr(zcfg, "stations", None) or []
    if len(stations) >= 2:
        days_by_station: Dict[str, Dict[str, Dict[str, float]]] = {}
        for s in stations:
            sid = str(s.get("idema", ""))
            if not sid:
                continue
            hist_path = bv3.AEMET_HIST_DIR / f"aemet_hist_{sid}_2010_2026.json"
            if hist_path.exists():
                raw = json.loads(hist_path.read_text(encoding="utf-8"))
                norm: Dict[str, Dict[str, float]] = {}
                for d_iso, rec in raw.items():
                    if not isinstance(rec, dict):
                        continue
                    entry: Dict[str, float] = {}
                    if rec.get("precip_mm") is not None:
                        entry["precip_mm"] = max(0.0, float(rec["precip_mm"]))
                    if rec.get("temp_2m_c") is not None:
                        entry["temp_2m_c"] = float(rec["temp_2m_c"])
                    if rec.get("tmin_c") is not None:
                        entry["temp_min_c"] = float(rec["tmin_c"])
                    elif rec.get("temp_min_c") is not None:
                        entry["temp_min_c"] = float(rec["temp_min_c"])
                    if rec.get("wind_kmh") is not None:
                        entry["wind_kmh"] = max(0.0, float(rec["wind_kmh"]))
                    if entry:
                        norm[d_iso] = entry
                if norm:
                    days_by_station[sid] = norm
        if len(days_by_station) >= 2:
            lat_c = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
            lon_c = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)
            return blend_station_days(days_by_station, stations, lat=lat_c, lon=lon_c, ref_elev_m=ref_elev)
    return ra._load_aemet_ground_truth(zid, ref_idema)


def _collect_pairs_for_period(zones_cfg: Dict[str, Any], period_id: str, leads: List[int]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for zid, zcfg in zones_cfg.items():
        cpath = ra.CACHE_DIR / f"prev17_{zid}_{period_id}.json"
        if not cpath.exists():
            continue
        st = zcfg.ref_station or {}
        st_elev = float(st.get("elev_m", 1159.0))
        gt_map = _load_zone_blended_ground_truth(zid, zcfg)
        fc_daily = ra._aggregate_daily_from_prev_runs(json.loads(cpath.read_text()), station_elev_m=st_elev)
        rows: List[Dict[str, Any]] = []
        for k in leads:
            common = (
                set(fc_daily["best_match"][k])
                & set(fc_daily["ecmwf_ifs025"][k])
                & set(fc_daily["ecmwf_aifs025_single"][k])
                & set(gt_map)
            )
            for d_iso in sorted(common):
                gt = gt_map[d_iso]
                pred = _prod_ensemble_pred(fc_daily, k, d_iso)
                row: Dict[str, Any] = {
                    "date": d_iso,
                    "lead": float(k),
                    "fc_t": pred["temp_2m_c"],
                    "fc_tn": pred["temp_min_c"],
                    "fc_p": pred["precip_mm"],
                }
                if "temp_2m_c" in gt:
                    row["obs_t"] = gt["temp_2m_c"]
                if "temp_min_c" in gt:
                    row["obs_tn"] = gt["temp_min_c"]
                if "precip_mm" in gt:
                    row["obs_p"] = gt["precip_mm"]
                rows.append(row)
        out[zid] = rows
    return out


def _deduplicate_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate overlapping forecast evaluation pairs by (lead, date) (e.g. Nov 16-30 overlap)."""
    seen: set[Tuple[int, str]] = set()
    out: List[Dict[str, Any]] = []
    for r in rows:
        key = (int(r["lead"]), str(r.get("date", "")))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def _fit_zone_calibration(train_rows: List[Dict[str, float]], rain_shrink: float = 0.55, tmin_shrink: float = 0.70) -> Dict[str, Any]:
    """Fit conservative shrunk orographic rain multiplier and nocturnal T_min offset on train data only."""
    p_obs = [r["obs_p"] for r in train_rows if "obs_p" in r]
    p_fc = [r["fc_p"] for r in train_rows if "obs_p" in r]
    sum_obs = float(sum(p_obs))
    sum_fc = float(sum(p_fc))
    raw_ratio = (sum_obs / sum_fc) if sum_fc > 10.0 else 1.0

    # Optimize rain multiplier directly on MAE + 0.30 * volume-bias penalty on train set, then shrink toward 1.0
    best_k = 1.0
    best_loss = 1e9
    obs_arr = np.array(p_obs, dtype=np.float64)
    fc_arr = np.array(p_fc, dtype=np.float64)
    for k_cand in np.linspace(0.55, 1.85, 131):
        pred_arr = fc_arr * k_cand
        mae = float(np.mean(np.abs(pred_arr - obs_arr)))
        vol_bias = abs(float(np.mean(pred_arr - obs_arr)))
        loss = mae + 0.35 * vol_bias
        if loss < best_loss:
            best_loss = loss
            best_k = float(k_cand)

    # Blend volume ratio (65%) with MAE-optimal k (35%) to avoid MAE-minimization dry bias, then shrink toward 1.0
    blended_k = 0.35 * best_k + 0.65 * float(np.clip(raw_ratio, 0.55, 1.85))
    k_rain = 1.0 + rain_shrink * (blended_k - 1.0)
    k_rain = float(np.clip(k_rain, 0.72, 1.45))

    # Residual zone-mean nocturnal T_min bias correction (local valley cold-air pooling is modeled
    # spatially as a zero-mean anomaly in downscale.py, so clamp tightly to prevent double-counting)
    tn_diffs = [r["fc_tn"] - r["obs_tn"] for r in train_rows if "obs_tn" in r]
    raw_tn_bias = float(np.mean(tn_diffs)) if tn_diffs else 0.0
    dt_min = float(np.clip(-0.40 * tmin_shrink * raw_tn_bias, -1.2, 0.8))

    return {
        "rain_mult": round(k_rain, 3),
        "tmin_offset_c": round(dt_min, 2),
        "train_raw_rain_ratio": round(raw_ratio, 3),
        "train_opt_rain_k": round(best_k, 3),
        "train_raw_tmin_bias_c": round(raw_tn_bias, 2),
        "train_n": len(train_rows),
    }


def _eval_l1(rows_by_zone: Dict[str, List[Dict[str, float]]], cal_by_zone: Dict[str, Dict[str, Any]], apply_cal: bool) -> Dict[str, Any]:
    all_recs: List[Dict[str, float]] = []
    by_zone: Dict[str, Any] = {}
    for zid, rows in rows_by_zone.items():
        cal = cal_by_zone.get(zid, {"rain_mult": 1.0, "tmin_offset_c": 0.0})
        k_r = cal["rain_mult"] if apply_cal else 1.0
        dt_n = cal["tmin_offset_c"] if apply_cal else 0.0
        z_recs = []
        for r in rows:
            nr = dict(r)
            nr["fc_p"] = max(0.0, r["fc_p"] * k_r)
            nr["fc_tn"] = r["fc_tn"] + dt_n
            z_recs.append(nr)
            all_recs.append(nr)
        by_zone[zid] = ra._summarize_model_records(z_recs)
    return {"overall": ra._summarize_model_records(all_recs), "by_zone": by_zone}


def _eval_l2_autumn_2026(zones_cfg: Dict[str, Any], cal_by_zone: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Strictly out-of-sample Level-2 Boletaculo raster evaluation on held-out Autumn 2026 (244 windows)."""
    profiles = load_species_profiles()
    profile = profiles["edulis"]
    results: Dict[str, Any] = {}

    for mode in ("v3_uncalibrated", "v3_orographic_calibrated"):
        apply_cal = mode == "v3_orographic_calibrated"
        mean_errs, p95_errs, ha_errs = [], [], []
        gt_p95_l, pr_p95_l = [], []
        by_zone_p95: Dict[str, List[float]] = {z: [] for z in BENCH_ZONES}
        by_zone_ha: Dict[str, List[float]] = {z: [] for z in BENCH_ZONES}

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
            cal = cal_by_zone.get(zid, {"rain_mult": 1.0, "tmin_offset_c": 0.0})
            k_r = cal["rain_mult"] if apply_cal else 1.0
            dt_n = cal["tmin_offset_c"] if apply_cal else 0.0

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
                    p_day = _prod_ensemble_pred(fc_daily, k, d_f)
                    merged[d_f]["temp_2m_c"] = p_day["temp_2m_c"]
                    merged[d_f]["temp_min_c"] = p_day["temp_min_c"] + dt_n
                    merged[d_f]["precip_mm"] = max(0.0, p_day["precip_mm"] * k_r)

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
                by_zone_p95[zid].append(abs(pr_m["p95_pct"] - gt_m["p95_pct"]))
                by_zone_ha[zid].append(abs(pr_m["opt_ha"] - gt_m["opt_ha"]))

        gt_a = np.array(gt_p95_l)
        pr_a = np.array(pr_p95_l)
        tp = int(np.sum((pr_a >= 65.0) & (gt_a >= 65.0)))
        fp = int(np.sum((pr_a >= 65.0) & (gt_a < 65.0)))
        fn = int(np.sum((pr_a < 65.0) & (gt_a >= 65.0)))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

        results[mode] = {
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
                z: {"p95_mae": round(float(np.mean(by_zone_p95[z])), 2), "ha_mae": round(float(np.mean(by_zone_ha[z])), 1)}
                for z in BENCH_ZONES
            },
        }
    return results


def main() -> None:
    zones_cfg = load_zones_config()

    # 1. Fit strictly on Autumn 2025 (+1..+7 d across all 8 AEMET stations)
    train_2025 = _collect_pairs_for_period(zones_cfg, "autumn_2025", leads=[1, 2, 3, 4, 5, 6, 7])
    cal_by_zone: Dict[str, Dict[str, Any]] = {}
    for zid in zones_cfg:
        cal_by_zone[zid] = _fit_zone_calibration(train_2025.get(zid, []))

    # 2. Out-of-sample Level 1 test on HELD-OUT 2026 (nov_dec_2026 all 8 zones + autumn_2026 4 zones)
    test_nd26 = _collect_pairs_for_period(zones_cfg, "nov_dec_2026", leads=[1, 2, 3, 4, 5, 6, 7])
    test_au26 = _collect_pairs_for_period(zones_cfg, "autumn_2026", leads=[1, 2, 3, 4, 5, 6, 7])
    test_2026_all: Dict[str, List[Dict[str, Any]]] = {}
    test_2026_med: Dict[str, List[Dict[str, Any]]] = {}
    for zid in zones_cfg:
        combined = _deduplicate_rows(test_au26.get(zid, []) + test_nd26.get(zid, []))
        if combined:
            test_2026_all[zid] = combined
            test_2026_med[zid] = [r for r in combined if r["lead"] >= 5]

    l1_all_base = _eval_l1(test_2026_all, cal_by_zone, apply_cal=False)
    l1_all_cal = _eval_l1(test_2026_all, cal_by_zone, apply_cal=True)
    l1_med_base = _eval_l1(test_2026_med, cal_by_zone, apply_cal=False)
    l1_med_cal = _eval_l1(test_2026_med, cal_by_zone, apply_cal=True)

    # 3. Out-of-sample Level 2 Boletaculo raster test on HELD-OUT Autumn 2026 (244 windows)
    l2_2026 = _eval_l2_autumn_2026(zones_cfg, cal_by_zone)

    study = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "train_period": "autumn_2025 (2025-09-15..2025-12-15, 8 AEMET stations)",
        "test_period_l1": "autumn_2026 + nov_dec_2026 (strictly out-of-sample 2026, 8 AEMET stations)",
        "test_period_l2": "autumn_2026 (2026-09-22..2026-11-30, 4 benchmark provinces, n=244)",
        "calibrated_params": cal_by_zone,
        "out_of_sample_l1_1_7d": {"baseline": l1_all_base["overall"], "calibrated": l1_all_cal["overall"]},
        "out_of_sample_l1_5_7d": {"baseline": l1_med_base["overall"], "calibrated": l1_med_cal["overall"]},
        "out_of_sample_l1_by_zone_1_7d": {
            zid: {"baseline": l1_all_base["by_zone"][zid], "calibrated": l1_all_cal["by_zone"][zid]}
            for zid in sorted(test_2026_all)
        },
        "out_of_sample_l2_boletaculo_2026": l2_2026,
    }
    OUT_STUDY.parent.mkdir(parents=True, exist_ok=True)
    OUT_STUDY.write_text(json.dumps(study, indent=2, ensure_ascii=False), encoding="utf-8")

    # Print crisp human summary
    print("=== CALIBRATED PARAMETERS (FIT STRICTLY ON AUTUMN 2025) ===")
    for zid, c in cal_by_zone.items():
        print(f"  {zid:20s} | rain_mult={c['rain_mult']:.3f}x (raw={c['train_raw_rain_ratio']:.2f}x) | tmin_offset={c['tmin_offset_c']:+.2f}°C (raw_bias={c['train_raw_tmin_bias_c']:+.2f}°C)")

    print("\n=== HELD-OUT 2026 LEVEL-1 METEOROLOGICAL (+1..+7 d, n=%d) ===" % l1_all_base["overall"]["n"])
    for lbl, b, c in [
        ("T_min MAE (°C)", l1_all_base["overall"]["temp_min"]["mae"], l1_all_cal["overall"]["temp_min"]["mae"]),
        ("T_min Bias (°C)", l1_all_base["overall"]["temp_min"]["bias"], l1_all_cal["overall"]["temp_min"]["bias"]),
        ("Frost ≤0°C F1", l1_all_base["overall"]["frost_le0c"]["f1"], l1_all_cal["overall"]["frost_le0c"]["f1"]),
        ("Precip MAE (mm)", l1_all_base["overall"]["precip_mm"]["mae"], l1_all_cal["overall"]["precip_mm"]["mae"]),
        ("Precip Bias (mm)", l1_all_base["overall"]["precip_mm"]["bias"], l1_all_cal["overall"]["precip_mm"]["bias"]),
        ("Rain ≥3mm F1", l1_all_base["overall"]["rain_ge3mm"]["f1"], l1_all_cal["overall"]["rain_ge3mm"]["f1"]),
    ]:
        print(f"  {lbl:18s}: {b} -> {c}")

    print("\n=== HELD-OUT 2026 LEVEL-1 MEDIUM-RANGE (+5..+7 d, n=%d) ===" % l1_med_base["overall"]["n"])
    for lbl, b, c in [
        ("T_min MAE (°C)", l1_med_base["overall"]["temp_min"]["mae"], l1_med_cal["overall"]["temp_min"]["mae"]),
        ("Frost ≤0°C F1", l1_med_base["overall"]["frost_le0c"]["f1"], l1_med_cal["overall"]["frost_le0c"]["f1"]),
        ("Precip MAE (mm)", l1_med_base["overall"]["precip_mm"]["mae"], l1_med_cal["overall"]["precip_mm"]["mae"]),
        ("Precip Bias (mm)", l1_med_base["overall"]["precip_mm"]["bias"], l1_med_cal["overall"]["precip_mm"]["bias"]),
        ("Rain ≥3mm F1", l1_med_base["overall"]["rain_ge3mm"]["f1"], l1_med_cal["overall"]["rain_ge3mm"]["f1"]),
    ]:
        print(f"  {lbl:18s}: {b} -> {c}")

    print("\n=== HELD-OUT AUTUMN 2026 LEVEL-2 BOLETACULO RASTERS (+7 d, n=244) ===")
    print(json.dumps(l2_2026, indent=2, ensure_ascii=False))

    # Write production config file
    cfg_payload = {
        "version": "1.0",
        "calibrated_on": "autumn_2025 (8 physical AEMET stations)",
        "validated_out_of_sample_on": "autumn_2026 + nov_dec_2026",
        "applies_to": "forecast_days_only (never modifies observed AEMET station days)",
        "zones": {
            zid: {
                "rain_mult": c["rain_mult"],
                "tmin_offset_c": c["tmin_offset_c"],
            }
            for zid, c in cal_by_zone.items()
        },
    }
    OUT_CONFIG.write_text(json.dumps(cfg_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved config -> {OUT_CONFIG}")
    print(f"Saved study  -> {OUT_STUDY}")


if __name__ == "__main__":
    main()

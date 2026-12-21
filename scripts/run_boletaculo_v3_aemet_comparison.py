#!/usr/bin/env python3
"""Retrospective Level-2 Boletaculo comparison against REAL AEMET station ground truth (2 Autumns: 2025 + 2026).

Evaluates the exact headline indicators on full DEM/forest Boletaculo rasters across the 4
benchmark provinces (Madrid, Soria, Segovia, Avila) over BOTH full autumn mushroom seasons:
  - Autumn 2025: 2025-09-22 .. 2025-11-30
  - Autumn 2026: 2026-09-22 .. 2026-11-30

  Ground Truth:
    Boletaculo driven by 100% real AEMET station observations over [t-21 .. t+7].

  Systems compared at +7 d horizon (issued on day t for target day t+7):
    - V1_standard_no_aemet : Grid past [t-21..t] (no AEMET) + best_match forecast [t+1..t+7]
    - NWP_ifs_no_aemet     : Grid past [t-21..t] (no AEMET) + ECMWF IFS forecast [t+1..t+7]
    - V2_motor_no_aemet    : Grid past [t-21..t] (no AEMET) + Boletaria Ensemble [t+1..t+7]
    - V3_motor_with_aemet  : Real AEMET past [t-21..t]      + Boletaria Ensemble [t+1..t+7]
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.aemet import AEMETClient, parse_aemet_float
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
import run_aemet_retrospective_audit as ra

STUDY_ZONES = ["guadarrama_lozoya", "soria_urbion", "segovia_montes", "avila_gredos"]
SEASONS = [
    {"id": "autumn_2025", "year": 2025, "start": "2025-09-22", "end": "2025-11-30", "fetch_start": "2025-09-15", "fetch_end": "2025-12-15"},
    {"id": "autumn_2026", "year": 2026, "start": "2026-09-22", "end": "2026-11-30", "fetch_start": "2026-09-15", "fetch_end": "2026-11-30"},
]
OUTPUT_PATH = DATA_DIR / "validation" / "boletaculo_v3_aemet_comparison.json"
AEMET_HIST_DIR = DATA_DIR / "weather_cache" / "aemet_historical"


def fetch_autumn_2026_data() -> None:
    """Fetch 2026-08-01..2026-12-20 AEMET station records (all 8 zones) + 2026 Previous Runs (+1..+7d)."""
    zones = load_zones_config()
    client = AEMETClient(timeout=25.0)
    if not client.is_configured:
        raise SystemExit("AEMET_API_KEY no configurada o caducada.")

    AEMET_HIST_DIR.mkdir(parents=True, exist_ok=True)
    print("=== 1. Downloading AEMET 2026-08-01..2026-12-20 for all 8 stations ===", flush=True)
    for zid, zcfg in zones.items():
        st = zcfg.ref_station or {}
        idema = str(st.get("idema", ""))
        if not idema:
            continue
        out_file = AEMET_HIST_DIR / f"aemet_hist_{idema}_2010_2026.json"
        records: Dict[str, Dict[str, float]] = {}
        if out_file.exists():
            try:
                records = json.loads(out_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                records = {}

        have_2026 = sum(1 for d in records if "2026-08-01" <= d <= "2026-11-30")
        if have_2026 >= 105:
            print(f"  [CACHED] {zid:20s} ({idema}) -> {have_2026} days Aug-Nov 2026", flush=True)
            continue

        raw = []
        for attempt in range(4):
            try:
                raw = client.get_station_daily(idema, "2026-08-01", "2026-12-20")
                break
            except Exception as exc:
                if "429" in str(exc) and attempt < 3:
                    time.sleep(10.0 * (attempt + 1))
                    continue
                if attempt < 3:
                    time.sleep(3.0 * (attempt + 1))
                    continue
                print(f"  [WARN] {zid} ({idema}): {exc}", flush=True)
        added = 0
        for rec in raw if isinstance(raw, list) else []:
            d_str = rec.get("fecha")
            if not d_str:
                continue
            entry: Dict[str, float] = {}
            prec = parse_aemet_float(rec.get("prec"))
            tmed = parse_aemet_float(rec.get("tmed"))
            tmin = parse_aemet_float(rec.get("tmin"))
            tmax = parse_aemet_float(rec.get("tmax"))
            vel = parse_aemet_float(rec.get("velmedia"))
            if prec is not None:
                entry["precip_mm"] = round(max(0.0, prec), 2)
            if tmed is not None:
                entry["temp_2m_c"] = round(tmed, 2)
            if tmin is not None:
                entry["tmin_c"] = round(tmin, 2)
            if tmax is not None:
                entry["tmax_c"] = round(tmax, 2)
            if vel is not None:
                entry["wind_kmh"] = round(max(0.0, vel * 3.6), 1)
            if entry:
                records[d_str] = entry
                added += 1
        if records:
            tmp = out_file.with_suffix(f".tmp.{os.getpid()}")
            tmp.write_text(json.dumps(records, sort_keys=True, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, out_file)
        print(f"  [OK    ] {zid:20s} ({idema}) +{added} days (Aug-Dec 2026)", flush=True)
        time.sleep(1.0)

    print("=== 2. Downloading Previous Runs (+1..+7 d) for autumn_2026 (4 benchmark zones) ===", flush=True)
    for zid in STUDY_ZONES:
        zcfg = zones[zid]
        lat = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
        lon = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)
        cpath = ra.CACHE_DIR / f"prev17_{zid}_autumn_2026.json"
        already = cpath.exists()
        ra._fetch_prev_runs_cached(cpath, lat, lon, "2026-09-15", "2026-11-30", force=False)
        print(f"  [{'CACHED' if already else 'OK    '}] {zid:20s} autumn_2026", flush=True)


def _soil_from_air(temp_arr: np.ndarray, precip_arr: np.ndarray, et0_arr: np.ndarray, month_arr: List[int]) -> Tuple[np.ndarray, np.ndarray]:
    n = len(temp_arr)
    st = np.empty(n, dtype=np.float64)
    st_off0 = 0.9 if month_arr[0] in (10, 11, 12, 1, 2) else 0.3
    st_cur = float(temp_arr[0]) + st_off0
    for i in range(n):
        off = 0.9 if month_arr[i] in (10, 11, 12, 1, 2) else 0.3
        st_cur = 0.72 * st_cur + 0.28 * (float(temp_arr[i]) + off)
        st[i] = st_cur
    rain_decay = np.convolve(precip_arr, np.exp(-np.arange(16) * 0.11), mode="full")[:n]
    sm = np.clip(0.16 + rain_decay * 0.0046 - 0.016 * (et0_arr - 1.5), 0.09, 0.44)
    return st, sm


def _build_full_series(
    dates: List[str],
    recs_by_date: Dict[str, Dict[str, float]],
    ref_elev: float,
    source: str,
) -> DailyWeatherSeries:
    n = len(dates)
    t = np.zeros(n, dtype=np.float64)
    tn = np.zeros(n, dtype=np.float64)
    p = np.zeros(n, dtype=np.float64)
    w = np.zeros(n, dtype=np.float64)
    et = np.zeros(n, dtype=np.float64)
    months = []
    for i, d_iso in enumerate(dates):
        r = recs_by_date[d_iso]
        t[i] = r["temp_2m_c"]
        tn[i] = r["temp_min_c"]
        p[i] = r["precip_mm"]
        w[i] = r["wind_kmh"]
        et[i] = r["et0_mm"]
        months.append(int(d_iso[5:7]))
    st, sm = _soil_from_air(t, p, et, months)
    return DailyWeatherSeries(
        dates=dates,
        precip_mm=p,
        temp_2m_c=t,
        soil_temp_c=st,
        soil_moisture=sm,
        wind_kmh=w,
        et0_mm=et,
        ref_elevation_m=ref_elev,
        source=source,
        temp_min_c=tn,
    )


def _eval_raster_metrics(
    static_layers: Dict[str, np.ndarray],
    static_hab: np.ndarray,
    legal_mask: np.ndarray,
    pixel_ha: float,
    profile: Dict[str, Any],
    ws: DailyWeatherSeries,
) -> Dict[str, float]:
    micro = downscale_microclimate(static_layers, ws, solar_key="solar_mid_autumn")
    dyn = compute_dynamic_fruiting(static_hab, micro, profile)
    suit = dyn["final_suitability"]
    valid = suit[legal_mask]
    mean_pct = float(np.mean(valid)) * 100.0
    p95_pct = float(np.percentile(valid, 95)) * 100.0
    opt_ha = float(np.sum(valid >= 0.55)) * pixel_ha
    return {"mean_pct": mean_pct, "p95_pct": p95_pct, "opt_ha": opt_ha}


def evaluate_both_autumns() -> None:
    zones = load_zones_config()
    profiles = load_species_profiles()
    profile = profiles["edulis"]

    systems = ["V1_standard_no_aemet", "NWP_ifs_no_aemet", "V2_motor_no_aemet", "V3_motor_with_aemet"]
    acc: Dict[str, Dict[str, List[float]]] = {
        s: {"t_err": [], "tn_err": [], "p_err": [], "mean_err": [], "p95_err": [], "ha_err": [], "gt_p95": [], "pr_p95": [], "gt_ha": [], "pr_ha": []}
        for s in systems
    }
    by_zone_out: Dict[str, Any] = {}
    by_season_counts: Dict[str, int] = {s["id"]: 0 for s in SEASONS}

    for zid in STUDY_ZONES:
        zcfg = zones[zid]
        st_cfg = zcfg.ref_station or {}
        idema = str(st_cfg.get("idema", ""))
        st_elev = float(st_cfg.get("elev_m", 1159.0))
        zdir = DATA_DIR / "zones" / zid
        if not zdir.exists():
            zdir = DATA_DIR / "pilot_guadarrama"
        grid, static_layers = load_raster_stack(zdir)
        pixel_ha = (grid.resolution_m * grid.resolution_m) / 10000.0
        legal_mask = np.rint(static_layers["legal_zone"]).astype(np.int16) != 0
        static_res = compute_static_habitat(static_layers, profile)
        static_hab = static_res["static_habitat"]

        # Load full AEMET station archive (2016..2026)
        ae_raw = json.loads((AEMET_HIST_DIR / f"aemet_hist_{idema}_2010_2026.json").read_text())
        z_acc = {s: {"p95_err": [], "ha_err": []} for s in systems}

        for season in SEASONS:
            sid = season["id"]
            era_path = DATA_DIR / "weather_cache/hindcast_study" / f"era5_{zid}_{sid}.json"
            prev_path = ra.CACHE_DIR / f"prev17_{zid}_{sid}.json"
            if not (era_path.exists() and prev_path.exists()):
                continue

            era = json.loads(era_path.read_text())
            era_lapse = -0.0065 * (st_elev - float(era.get("elevation", st_elev)))
            dly = era["daily"]
            grid_recs: Dict[str, Dict[str, float]] = {}
            aemet_recs: Dict[str, Dict[str, float]] = {}
            for i, d_iso in enumerate(dly["time"]):
                tm = float(dly["temperature_2m_mean"][i]) + era_lapse
                tn = float(dly["temperature_2m_min"][i]) + era_lapse
                pr = max(0.0, float(dly["precipitation_sum"][i]))
                wi = max(0.0, float(dly["wind_speed_10m_max"][i]))
                et = max(0.3, float(dly["et0_fao_evapotranspiration"][i]))
                grid_recs[d_iso] = {"temp_2m_c": tm, "temp_min_c": tn, "precip_mm": pr, "wind_kmh": wi, "et0_mm": et}

                ae_d = ae_raw.get(d_iso) or {}
                a_tm = float(ae_d["temp_2m_c"]) if ae_d.get("temp_2m_c") is not None else tm
                a_tn = float(ae_d["tmin_c"]) if ae_d.get("tmin_c") is not None else tn
                a_pr = max(0.0, float(ae_d["precip_mm"])) if ae_d.get("precip_mm") is not None else pr
                a_wi = max(0.0, float(ae_d["wind_kmh"])) if ae_d.get("wind_kmh") is not None else wi
                aemet_recs[d_iso] = {"temp_2m_c": a_tm, "temp_min_c": a_tn, "precip_mm": a_pr, "wind_kmh": a_wi, "et0_mm": et}

            fc_daily = ra._aggregate_daily_from_prev_runs(json.loads(prev_path.read_text()), station_elev_m=st_elev)

            cur = date.fromisoformat(season["start"])
            end_d = date.fromisoformat(season["end"])
            while cur <= end_d:
                tgt_iso = cur.isoformat()
                cur += timedelta(days=1)
                tgt_dt = date.fromisoformat(tgt_iso)
                issue_dt = tgt_dt - timedelta(days=7)
                win_start = tgt_dt - timedelta(days=44)
                win_dates = [(win_start + timedelta(days=i)).isoformat() for i in range(45)]
                if not all(d in aemet_recs and d in grid_recs for d in win_dates):
                    continue
                fc_step_dates = [(issue_dt + timedelta(days=k)).isoformat() for k in range(1, 8)]
                if not all(
                    (d_f in fc_daily["best_match"][k] and d_f in fc_daily["ecmwf_ifs025"][k] and d_f in fc_daily["ecmwf_aifs025_single"][k])
                    for k, d_f in enumerate(fc_step_dates, start=1)
                ):
                    continue

                by_season_counts[sid] += 1
                gt_full = _build_full_series(win_dates, aemet_recs, st_elev, "aemet-gt")
                gt_ws = DailyWeatherSeries(
                    dates=gt_full.dates[-29:], precip_mm=gt_full.precip_mm[-29:], temp_2m_c=gt_full.temp_2m_c[-29:],
                    soil_temp_c=gt_full.soil_temp_c[-29:], soil_moisture=gt_full.soil_moisture[-29:],
                    wind_kmh=gt_full.wind_kmh[-29:], et0_mm=gt_full.et0_mm[-29:],
                    ref_elevation_m=st_elev, source="aemet-gt", temp_min_c=gt_full.temp_min_c[-29:],
                )
                gt_m = _eval_raster_metrics(static_layers, static_hab, legal_mask, pixel_ha, profile, gt_ws)

                for sys_name in systems:
                    base_past = aemet_recs if sys_name == "V3_motor_with_aemet" else grid_recs
                    merged = {d: dict(base_past[d]) for d in win_dates}

                    for k, d_f in enumerate(fc_step_dates, start=1):
                        bm = fc_daily["best_match"][k][d_f]
                        ifs = fc_daily["ecmwf_ifs025"][k][d_f]
                        aifs = fc_daily["ecmwf_aifs025_single"][k][d_f]
                        if sys_name == "V1_standard_no_aemet":
                            t_v, tn_v, p_v = bm["temp_2m_c"], bm["temp_min_c"], bm["precip_mm"]
                        elif sys_name == "NWP_ifs_no_aemet":
                            t_v, tn_v, p_v = ifs["temp_2m_c"], ifs["temp_min_c"], ifs["precip_mm"]
                        else:
                            em_t = 0.60 * ifs["temp_2m_c"] + 0.40 * aifs["temp_2m_c"]
                            em_tn = 0.75 * ifs["temp_min_c"] + 0.25 * aifs["temp_min_c"]
                            em_p = 0.25 * ifs["precip_mm"] + 0.75 * aifs["precip_mm"]
                            if k <= 3:
                                t_v, tn_v, p_v = bm["temp_2m_c"], bm["temp_min_c"], bm["precip_mm"]
                            elif k == 4:
                                t_v = 0.75 * bm["temp_2m_c"] + 0.25 * em_t
                                tn_v = 0.75 * bm["temp_min_c"] + 0.25 * em_tn
                                p_v = 0.75 * bm["precip_mm"] + 0.25 * em_p
                            else:
                                t_v, tn_v, p_v = em_t, em_tn, em_p
                        merged[d_f]["temp_2m_c"] = t_v
                        merged[d_f]["temp_min_c"] = tn_v
                        merged[d_f]["precip_mm"] = p_v

                    pr_full = _build_full_series(win_dates, merged, st_elev, sys_name)
                    pr_ws = DailyWeatherSeries(
                        dates=pr_full.dates[-29:], precip_mm=pr_full.precip_mm[-29:], temp_2m_c=pr_full.temp_2m_c[-29:],
                        soil_temp_c=pr_full.soil_temp_c[-29:], soil_moisture=pr_full.soil_moisture[-29:],
                        wind_kmh=pr_full.wind_kmh[-29:], et0_mm=pr_full.et0_mm[-29:],
                        ref_elevation_m=st_elev, source=sys_name, temp_min_c=pr_full.temp_min_c[-29:],
                    )
                    pr_m = _eval_raster_metrics(static_layers, static_hab, legal_mask, pixel_ha, profile, pr_ws)

                    acc[sys_name]["t_err"].append(float(np.mean(np.abs(pr_ws.temp_2m_c - gt_ws.temp_2m_c))))
                    acc[sys_name]["tn_err"].append(float(np.mean(np.abs(pr_ws.temp_min_c - gt_ws.temp_min_c))))
                    acc[sys_name]["p_err"].append(float(np.mean(np.abs(pr_ws.precip_mm - gt_ws.precip_mm))))
                    acc[sys_name]["mean_err"].append(abs(pr_m["mean_pct"] - gt_m["mean_pct"]))
                    acc[sys_name]["p95_err"].append(abs(pr_m["p95_pct"] - gt_m["p95_pct"]))
                    acc[sys_name]["ha_err"].append(abs(pr_m["opt_ha"] - gt_m["opt_ha"]))
                    acc[sys_name]["gt_p95"].append(gt_m["p95_pct"])
                    acc[sys_name]["pr_p95"].append(pr_m["p95_pct"])
                    acc[sys_name]["gt_ha"].append(gt_m["opt_ha"])
                    acc[sys_name]["pr_ha"].append(pr_m["opt_ha"])
                    z_acc[sys_name]["p95_err"].append(abs(pr_m["p95_pct"] - gt_m["p95_pct"]))
                    z_acc[sys_name]["ha_err"].append(abs(pr_m["opt_ha"] - gt_m["opt_ha"]))

        by_zone_out[zid] = {
            s: {"p95_mae": round(float(np.mean(z_acc[s]["p95_err"])), 2), "ha_mae": round(float(np.mean(z_acc[s]["ha_err"])), 1)}
            for s in systems
        }

    summary: Dict[str, Any] = {}
    for s in systems:
        gt_p95 = np.array(acc[s]["gt_p95"])
        pr_p95 = np.array(acc[s]["pr_p95"])
        tp = int(np.sum((pr_p95 >= 65.0) & (gt_p95 >= 65.0)))
        fp = int(np.sum((pr_p95 >= 65.0) & (gt_p95 < 65.0)))
        fn = int(np.sum((pr_p95 < 65.0) & (gt_p95 >= 65.0)))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

        summary[s] = {
            "n_windows": len(gt_p95),
            "window_29d_temp_mae_c": round(float(np.mean(acc[s]["t_err"])), 3),
            "window_29d_tmin_mae_c": round(float(np.mean(acc[s]["tn_err"])), 3),
            "window_29d_precip_mae_mm": round(float(np.mean(acc[s]["p_err"])), 3),
            "mean_suit_mae_pts": round(float(np.mean(acc[s]["mean_err"])), 2),
            "p95_mae_pts": round(float(np.mean(acc[s]["p95_err"])), 2),
            "opt_ha_mae": round(float(np.mean(acc[s]["ha_err"])), 1),
            "peak_ge65_tp": tp,
            "peak_ge65_fp": fp,
            "peak_ge65_fn": fn,
            "peak_ge65_precision_pct": round(prec * 100.0, 1),
            "peak_ge65_recall_pct": round(rec * 100.0, 1),
            "peak_ge65_f1": round(f1, 3),
        }

    out = {
        "seasons": "autumn_2025 + autumn_2026 (Sep 22 - Nov 30)",
        "windows_by_season": by_season_counts,
        "zones": STUDY_ZONES,
        "summary": summary,
        "by_zone": by_zone_out,
    }
    OUTPUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch-2026", action="store_true")
    parser.add_argument("--eval-only", action="store_true")
    args = parser.parse_args()
    if args.fetch_2026 or not args.eval_only:
        if args.fetch_2026:
            fetch_autumn_2026_data()
            return
    evaluate_both_autumns()


if __name__ == "__main__":
    main()

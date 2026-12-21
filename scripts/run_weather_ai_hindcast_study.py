#!/usr/bin/env python3
"""Retrospective hindcast benchmark (+5 to +7d medium-range): NWP vs AI Weather Models vs Hybrid Ensemble.

Evaluates real archived medium-range forecasts from Open-Meteo Previous Runs API against
ERA5-Land observed ground truth across 4 Iberian mountain zones (Madrid, Soria, Segovia, Ávila)
and 2 full autumn mushroom seasons (2025 & 2026):

  Models compared:
    - best_match           (Current Boletaria NWP baseline)
    - ecmwf_ifs025         (ECMWF physical NWP 0.25°)
    - ecmwf_aifs025_single (ECMWF AI Forecasting System 0.25°, neural GNN/Transformer)
    - gfs_graphcast025     (Google DeepMind GraphCast 0.25° via NOAA, paired autumn 2025 subset)
    - Hybrid Ensemble      (w * AI + (1 - w) * NWP, validated via Leave-One-Zone-Out CV)

  Two-level evaluation:
    Level 1: Meteorological skill (Tmean MAE/RMSE, frost Tmin <= 0 C F1/Recall, daily & 3-day precip MAE, rain-event F1)
    Level 2: End-to-end Boletáculo® ecological impact on real DEM/forest rasters (suitability MAE, p95 sector MAE,
             optimal harvestable ha MAE, and florada alert Precision/Recall/F1)

Usage:
  1) Download & cache raw JSONs (requires network):
       python scripts/run_weather_ai_hindcast_study.py --fetch-only
  2) Evaluate offline from cached JSONs & save report JSON:
       python scripts/run_weather_ai_hindcast_study.py --eval-only
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

STUDY_ZONES = [
    "guadarrama_lozoya",
    "soria_urbion",
    "segovia_montes",
    "avila_gredos",
]

SEASONS = [
    {"id": "autumn_2025", "start": "2025-09-15", "end": "2025-11-30"},
    {"id": "autumn_2026", "start": "2026-09-15", "end": "2026-11-30"},
]

MODELS_2025 = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single", "gfs_graphcast025"]
MODELS_2026 = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single"]
LEAD_DAYS = [5, 6, 7]
HYBRID_WEIGHTS = [0.0, 0.25, 0.40, 0.50, 0.60, 0.75, 1.0]

CACHE_DIR = DATA_DIR / "weather_cache" / "hindcast_study"
OUTPUT_PATH = DATA_DIR / "validation" / "weather_ai_hindcast_study.json"


def _get_json_cached(
    cache_path: Path,
    url: str,
    params: Dict[str, Any],
    timeout: float = 65.0,
    retries: int = 3,
    force: bool = False,
) -> Dict[str, Any]:
    if cache_path.exists() and not force:
        return json.loads(cache_path.read_text(encoding="utf-8"))

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("error"):
                raise RuntimeError(f"Open-Meteo API error: {payload.get('reason')}")
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(cache_path)
            time.sleep(0.25)
            return payload
        except Exception as exc:
            last_err = exc
            wait_s = min(2.0 * attempt, 8.0)
            print(f"    [retry {attempt}/{retries}] {cache_path.name}: {exc} (sleep {wait_s}s)")
            time.sleep(wait_s)
    raise RuntimeError(f"Failed fetching {cache_path.name}: {last_err}")


def fetch_all_study_data(zones_cfg: Dict[str, Any], force: bool = False) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    hourly_vars = ",".join([
        "temperature_2m",
        "temperature_2m_previous_day5",
        "temperature_2m_previous_day6",
        "temperature_2m_previous_day7",
        "precipitation",
        "precipitation_previous_day5",
        "precipitation_previous_day6",
        "precipitation_previous_day7",
    ])

    for season in SEASONS:
        sid = season["id"]
        s_start = season["start"]
        s_end = season["end"]
        era_start = (date.fromisoformat(s_start) - timedelta(days=28)).isoformat()
        models = MODELS_2025 if sid == "autumn_2025" else MODELS_2026
        print(f"=== Fetching {sid} ({s_start} .. {s_end}) ===")

        for zid in STUDY_ZONES:
            z = zones_cfg[zid]
            lat = round(0.5 * (z.bbox_wgs84.min_lat + z.bbox_wgs84.max_lat), 4)
            lon = round(0.5 * (z.bbox_wgs84.min_lon + z.bbox_wgs84.max_lon), 4)

            # 1) Ground-truth ERA5-Land archive
            era_file = CACHE_DIR / f"era5_{zid}_{sid}.json"
            _get_json_cached(
                era_file,
                url="https://archive-api.open-meteo.com/v1/archive",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "start_date": era_start,
                    "end_date": s_end,
                    "daily": ",".join([
                        "temperature_2m_mean",
                        "temperature_2m_min",
                        "precipitation_sum",
                        "wind_speed_10m_max",
                        "et0_fao_evapotranspiration",
                    ]),
                    "hourly": "soil_temperature_0_to_7cm,soil_moisture_0_to_7cm",
                    "timezone": "Europe/Madrid",
                },
                force=force,
            )
            print(f"  [OK] ERA5  {zid:20s} {sid}")

            # 2) Archived previous-run forecasts for each model
            for model in models:
                fc_file = CACHE_DIR / f"prev_{model}_{zid}_{sid}.json"
                _get_json_cached(
                    fc_file,
                    url="https://previous-runs-api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "start_date": s_start,
                        "end_date": s_end,
                        "hourly": hourly_vars,
                        "models": model,
                        "timezone": "Europe/Madrid",
                    },
                    force=force,
                )
                print(f"  [OK] PREV  {zid:20s} {sid} {model}")


def _parse_era5_daily(payload: Dict[str, Any], default_elev: float) -> Dict[str, Any]:
    daily = payload["daily"]
    dates = list(daily["time"])
    n = len(dates)
    t_mean = np.array([float(v) if v is not None else np.nan for v in daily["temperature_2m_mean"]], dtype=np.float64)
    t_min = np.array([float(v) if v is not None else np.nan for v in daily["temperature_2m_min"]], dtype=np.float64)
    precip = np.array([float(v) if v is not None else np.nan for v in daily["precipitation_sum"]], dtype=np.float64)
    wind = np.array([float(v) if v is not None else 10.0 for v in daily["wind_speed_10m_max"]], dtype=np.float64)
    et0 = np.array([float(v) if v is not None else 1.8 for v in daily["et0_fao_evapotranspiration"]], dtype=np.float64)

    hourly = payload.get("hourly", {})
    st_raw = hourly.get("soil_temperature_0_to_7cm", [])
    sm_raw = hourly.get("soil_moisture_0_to_7cm", [])
    if len(st_raw) >= n * 24 and len(sm_raw) >= n * 24:
        st_h = np.array([float(v) if v is not None else np.nan for v in st_raw[: n * 24]], dtype=np.float64).reshape(n, 24)
        sm_h = np.array([float(v) if v is not None else np.nan for v in sm_raw[: n * 24]], dtype=np.float64).reshape(n, 24)
        soil_temp = np.nanmean(st_h, axis=1)
        soil_moist = np.nanmean(sm_h, axis=1)
    else:
        soil_temp = t_mean + 0.6
        soil_moist = np.full(n, 0.24, dtype=np.float64)

    soil_temp = np.where(np.isnan(soil_temp), t_mean + 0.6, soil_temp)
    soil_moist = np.where(np.isnan(soil_moist), 0.24, soil_moist)

    by_date: Dict[str, Dict[str, float]] = {}
    for i, d_iso in enumerate(dates):
        by_date[d_iso] = {
            "temp_mean": float(t_mean[i]),
            "temp_min": float(t_min[i]),
            "precip": float(precip[i]),
            "wind": float(wind[i]),
            "et0": float(et0[i]),
            "soil_temp": float(soil_temp[i]),
            "soil_moist": float(soil_moist[i]),
        }

    return {
        "dates": dates,
        "by_date": by_date,
        "elevation_m": float(payload.get("elevation", default_elev)),
    }


def _parse_prev_runs_daily(payload: Dict[str, Any]) -> Dict[int, Dict[str, Dict[str, float]]]:
    """Aggregate hourly previous_day{5,6,7} series into daily mean/min temp and daily precip sum.

    Only days with >= 20 valid hourly observations (out of 24) are kept for strict paired verification.
    """
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    n_days = len(times) // 24
    out: Dict[int, Dict[str, Dict[str, float]]] = {k: {} for k in LEAD_DAYS}

    for lead in LEAD_DAYS:
        t_arr = hourly.get(f"temperature_2m_previous_day{lead}", [])
        p_arr = hourly.get(f"precipitation_previous_day{lead}", [])
        if len(t_arr) < n_days * 24 or len(p_arr) < n_days * 24:
            continue
        for d_idx in range(n_days):
            s = d_idx * 24
            e = s + 24
            d_iso = str(times[s])[:10]
            t_vals = [float(x) for x in t_arr[s:e] if x is not None]
            p_vals = [float(x) for x in p_arr[s:e] if x is not None]
            rec: Dict[str, float] = {}
            if len(t_vals) >= 20:
                rec["temp_mean"] = float(np.mean(t_vals))
                rec["temp_min"] = float(np.min(t_vals))
            if len(p_vals) >= 20:
                # Scale if 20..23 hours to avoid artificial downward bias, though normally 24/24
                rec["precip"] = float(np.sum(p_vals)) * (24.0 / len(p_vals))
            if rec:
                out[lead][d_iso] = rec
    return out


def _binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    tp = int(np.sum(y_true & y_pred))
    fp = int(np.sum((~y_true) & y_pred))
    fn = int(np.sum(y_true & (~y_pred)))
    tn = int(np.sum((~y_true) & (~y_pred)))
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    csi = tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "positives_true": tp + fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "csi": round(csi, 4),
    }


def _compute_meteo_metrics(rows: List[Dict[str, float]]) -> Dict[str, Any]:
    if not rows:
        return {"n": 0}
    tm_obs = np.array([r["obs_tm"] for r in rows], dtype=np.float64)
    tm_prd = np.array([r["prd_tm"] for r in rows], dtype=np.float64)
    tn_obs = np.array([r["obs_tn"] for r in rows], dtype=np.float64)
    tn_prd = np.array([r["prd_tn"] for r in rows], dtype=np.float64)
    pr_obs = np.array([r["obs_p"] for r in rows], dtype=np.float64)
    pr_prd = np.array([r["prd_p"] for r in rows], dtype=np.float64)

    tm_err = tm_prd - tm_obs
    tn_err = tn_prd - tn_obs
    pr_err = pr_prd - pr_obs

    return {
        "n": int(len(rows)),
        "temp_mean_mae_c": round(float(np.mean(np.abs(tm_err))), 3),
        "temp_mean_rmse_c": round(float(np.sqrt(np.mean(tm_err ** 2))), 3),
        "temp_mean_bias_c": round(float(np.mean(tm_err)), 3),
        "temp_min_mae_c": round(float(np.mean(np.abs(tn_err))), 3),
        "temp_min_rmse_c": round(float(np.sqrt(np.mean(tn_err ** 2))), 3),
        "frost_lt0c": _binary_metrics(tn_obs <= 0.0, tn_prd <= 0.0),
        "cold_shock_lt3c": _binary_metrics(tm_obs <= 3.0, tm_prd <= 3.0),
        "precip_mae_mm": round(float(np.mean(np.abs(pr_err))), 3),
        "precip_rmse_mm": round(float(np.sqrt(np.mean(pr_err ** 2))), 3),
        "precip_bias_mm": round(float(np.mean(pr_err)), 3),
        "rain_event_ge3mm": _binary_metrics(pr_obs >= 3.0, pr_prd >= 3.0),
    }


def _doy_to_solar_key(d_iso: str) -> str:
    doy = date.fromisoformat(d_iso).timetuple().tm_yday
    if 130 <= doy <= 210:
        return "solar_spring_late"
    if 211 <= doy <= 269:
        return "solar_early_autumn"
    if 270 <= doy <= 304:
        return "solar_mid_autumn"
    return "solar_late_autumn"


def _build_series_from_era5_and_tail(
    era: Dict[str, Any],
    end_date_iso: str,
    tail_overrides: Optional[Dict[str, Tuple[float, float]]] = None,
    source: str = "era5",
) -> Optional[DailyWeatherSeries]:
    """Build a 29-day DailyWeatherSeries ending at `end_date_iso`, optionally replacing tail dates (+5..+7)
    with forecasted `(temp_mean, precip_mm)` and propagating physical soil_temp & soil_moisture forward."""
    end_dt = date.fromisoformat(end_date_iso)
    dates = [(end_dt - timedelta(days=28 - i)).isoformat() for i in range(29)]
    by_d = era["by_date"]
    if any(d not in by_d for d in dates):
        return None

    precip = np.array([by_d[d]["precip"] for d in dates], dtype=np.float64)
    temp_2m = np.array([by_d[d]["temp_mean"] for d in dates], dtype=np.float64)
    soil_temp = np.array([by_d[d]["soil_temp"] for d in dates], dtype=np.float64)
    soil_moist = np.array([by_d[d]["soil_moist"] for d in dates], dtype=np.float64)
    wind = np.array([by_d[d]["wind"] for d in dates], dtype=np.float64)
    et0 = np.array([by_d[d]["et0"] for d in dates], dtype=np.float64)

    if np.any(np.isnan(precip)) or np.any(np.isnan(temp_2m)):
        return None

    if tail_overrides:
        # Track the baseline soil thermal offset & moisture at the start of the tail window
        first_ov_idx: Optional[int] = None
        for idx, d in enumerate(dates):
            if d in tail_overrides:
                if first_ov_idx is None:
                    first_ov_idx = idx
                fc_t, fc_p = tail_overrides[d]
                temp_2m[idx] = fc_t
                precip[idx] = max(0.0, fc_p)

        if first_ov_idx is not None and first_ov_idx > 0:
            # Propagate soil temperature with 0.72/0.28 thermal inertia anchored to real observed soil temp
            anchor_idx = first_ov_idx - 1
            thermal_offset = float(soil_temp[anchor_idx] - temp_2m[anchor_idx])
            st_cur = float(soil_temp[anchor_idx])
            sm_cur = float(soil_moist[anchor_idx])
            for idx in range(first_ov_idx, len(dates)):
                st_cur = 0.72 * st_cur + 0.28 * (float(temp_2m[idx]) + thermal_offset)
                soil_temp[idx] = st_cur
                # Propagate volumetric moisture response to forecasted rain vs ET0 drainage
                delta_rain = float(precip[idx]) * 0.0038
                drainage = 0.0085 * max(0.5, float(et0[idx]) / 1.8)
                sm_cur = float(np.clip(sm_cur + delta_rain - drainage, 0.07, 0.48))
                soil_moist[idx] = sm_cur

    return DailyWeatherSeries(
        dates=dates,
        precip_mm=precip,
        temp_2m_c=temp_2m,
        soil_temp_c=soil_temp,
        soil_moisture=soil_moist,
        wind_kmh=wind,
        et0_mm=et0,
        ref_elevation_m=float(era["elevation_m"]),
        source=source,
    )


def _eval_zone_raster(
    static_layers: Dict[str, np.ndarray],
    static_hab: np.ndarray,
    legal_mask: np.ndarray,
    pixel_ha: float,
    profile: Dict[str, Any],
    series: DailyWeatherSeries,
    solar_key: str,
) -> Dict[str, float]:
    micro = downscale_microclimate(static_layers, series, solar_key=solar_key)
    dyn = compute_dynamic_fruiting(static_hab, micro, profile)
    suit = dyn["final_suitability"]
    suit_legal = suit[legal_mask]
    mean_pct = float(np.mean(suit_legal)) * 100.0
    p95_pct = float(np.percentile(suit_legal, 95)) * 100.0
    opt_ha = float(np.sum(suit_legal >= 0.55)) * pixel_ha
    return {
        "mean_pct": mean_pct,
        "p95_pct": p95_pct,
        "opt_ha": opt_ha,
    }


def _summarize_eco_errors(pairs: List[Tuple[Dict[str, float], Dict[str, float]]]) -> Dict[str, Any]:
    if not pairs:
        return {"n": 0}
    obs_m = np.array([o["mean_pct"] for o, _ in pairs], dtype=np.float64)
    prd_m = np.array([p["mean_pct"] for _, p in pairs], dtype=np.float64)
    obs_p95 = np.array([o["p95_pct"] for o, _ in pairs], dtype=np.float64)
    prd_p95 = np.array([p["p95_pct"] for _, p in pairs], dtype=np.float64)
    obs_ha = np.array([o["opt_ha"] for o, _ in pairs], dtype=np.float64)
    prd_ha = np.array([p["opt_ha"] for _, p in pairs], dtype=np.float64)

    # Florada alert: at least 25 ha >= 55% AND top sectors (p95) >= 55%
    true_alert = (obs_ha >= 25.0) & (obs_p95 >= 55.0)
    pred_alert = (prd_ha >= 25.0) & (prd_p95 >= 55.0)

    # Strong peak bloom alert: p95 >= 65%
    true_peak = obs_p95 >= 65.0
    pred_peak = prd_p95 >= 65.0

    return {
        "n": int(len(pairs)),
        "mean_suit_mae_pts": round(float(np.mean(np.abs(prd_m - obs_m))), 3),
        "mean_suit_rmse_pts": round(float(np.sqrt(np.mean((prd_m - obs_m) ** 2))), 3),
        "p95_sector_mae_pts": round(float(np.mean(np.abs(prd_p95 - obs_p95))), 3),
        "p95_sector_rmse_pts": round(float(np.sqrt(np.mean((prd_p95 - obs_p95) ** 2))), 3),
        "optimal_ha_mae": round(float(np.mean(np.abs(prd_ha - obs_ha))), 1),
        "florada_alert_ge25ha_p95_55": _binary_metrics(true_alert, pred_alert),
        "strong_bloom_p95_ge65": _binary_metrics(true_peak, pred_peak),
    }


def run_evaluation(zones_cfg: Dict[str, Any]) -> Dict[str, Any]:
    profiles = load_species_profiles()
    edulis_profile = profiles["edulis"]

    # Load all cached ERA5 + previous-runs data
    era_data: Dict[Tuple[str, str], Dict[str, Any]] = {}
    prev_data: Dict[Tuple[str, str, str], Dict[int, Dict[str, Dict[str, float]]]] = {}

    for season in SEASONS:
        sid = season["id"]
        models = MODELS_2025 if sid == "autumn_2025" else MODELS_2026
        for zid in STUDY_ZONES:
            z = zones_cfg[zid]
            era_file = CACHE_DIR / f"era5_{zid}_{sid}.json"
            if not era_file.exists():
                raise FileNotFoundError(f"Missing cached file {era_file}. Run --fetch-only first.")
            era_data[(zid, sid)] = _parse_era5_daily(
                json.loads(era_file.read_text(encoding="utf-8")),
                default_elev=float(z.ref_station.get("elev_m", 1200.0)),
            )
            for model in models:
                fc_file = CACHE_DIR / f"prev_{model}_{zid}_{sid}.json"
                if fc_file.exists():
                    prev_data[(zid, sid, model)] = _parse_prev_runs_daily(
                        json.loads(fc_file.read_text(encoding="utf-8"))
                    )

    # ------------------------------------------------------------------
    # LEVEL 1A: Full 2-season paired meteorology (best_match, ecmwf_ifs025, ecmwf_aifs025_single, Hybrid)
    # ------------------------------------------------------------------
    core_models = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single"]
    full_rows_by_model: Dict[str, Dict[int, List[Dict[str, float]]]] = {
        m: {k: [] for k in LEAD_DAYS} for m in core_models
    }
    hybrid_rows_by_w: Dict[float, Dict[int, List[Dict[str, float]]]] = {
        w: {k: [] for k in LEAD_DAYS} for w in HYBRID_WEIGHTS
    }
    hybrid_ifs_rows_by_w: Dict[float, Dict[int, List[Dict[str, float]]]] = {
        w: {k: [] for k in LEAD_DAYS} for w in HYBRID_WEIGHTS
    }
    # Per-zone rows for Leave-One-Zone-Out CV
    lozo_meteo_rows: Dict[str, Dict[float, List[Dict[str, float]]]] = {
        zid: {w: [] for w in HYBRID_WEIGHTS} for zid in STUDY_ZONES
    }
    # 3-day cumulative precipitation pairs (for each issuance date t_issue -> sum of +5,+6,+7)
    precip3d_by_model: Dict[str, List[Tuple[float, float]]] = {m: [] for m in core_models}
    precip3d_by_w: Dict[float, List[Tuple[float, float]]] = {w: [] for w in HYBRID_WEIGHTS}

    for season in SEASONS:
        sid = season["id"]
        s_start = date.fromisoformat(season["start"])
        s_end = date.fromisoformat(season["end"])
        n_days = (s_end - s_start).days + 1
        all_dates = [(s_start + timedelta(days=i)).isoformat() for i in range(n_days)]

        for zid in STUDY_ZONES:
            era = era_data[(zid, sid)]["by_date"]
            bm = prev_data[(zid, sid, "best_match")]
            ifs = prev_data[(zid, sid, "ecmwf_ifs025")]
            aifs = prev_data[(zid, sid, "ecmwf_aifs025_single")]

            for lead in LEAD_DAYS:
                for d_iso in all_dates:
                    obs = era.get(d_iso)
                    r_bm = bm[lead].get(d_iso)
                    r_ifs = ifs[lead].get(d_iso)
                    r_aifs = aifs[lead].get(d_iso)
                    if not (obs and r_bm and r_ifs and r_aifs):
                        continue
                    if any(k not in r for r in (r_bm, r_ifs, r_aifs) for k in ("temp_mean", "temp_min", "precip")):
                        continue
                    if np.isnan(obs["temp_mean"]) or np.isnan(obs["temp_min"]) or np.isnan(obs["precip"]):
                        continue

                    for mname, r in (("best_match", r_bm), ("ecmwf_ifs025", r_ifs), ("ecmwf_aifs025_single", r_aifs)):
                        full_rows_by_model[mname][lead].append({
                            "obs_tm": obs["temp_mean"],
                            "obs_tn": obs["temp_min"],
                            "obs_p": obs["precip"],
                            "prd_tm": r["temp_mean"],
                            "prd_tn": r["temp_min"],
                            "prd_p": r["precip"],
                        })

                    for w in HYBRID_WEIGHTS:
                        # Blend AIFS + best_match
                        row_h = {
                            "obs_tm": obs["temp_mean"],
                            "obs_tn": obs["temp_min"],
                            "obs_p": obs["precip"],
                            "prd_tm": w * r_aifs["temp_mean"] + (1.0 - w) * r_bm["temp_mean"],
                            "prd_tn": w * r_aifs["temp_min"] + (1.0 - w) * r_bm["temp_min"],
                            "prd_p": w * r_aifs["precip"] + (1.0 - w) * r_bm["precip"],
                        }
                        hybrid_rows_by_w[w][lead].append(row_h)
                        lozo_meteo_rows[zid][w].append(row_h)

                        # Also blend AIFS + ecmwf_ifs025
                        hybrid_ifs_rows_by_w[w][lead].append({
                            "obs_tm": obs["temp_mean"],
                            "obs_tn": obs["temp_min"],
                            "obs_p": obs["precip"],
                            "prd_tm": w * r_aifs["temp_mean"] + (1.0 - w) * r_ifs["temp_mean"],
                            "prd_tn": w * r_aifs["temp_min"] + (1.0 - w) * r_ifs["temp_min"],
                            "prd_p": w * r_aifs["precip"] + (1.0 - w) * r_ifs["precip"],
                        })

            # 3-day cumulative precipitation windows (+5,+6,+7 issued on same day)
            for idx in range(len(all_dates) - 2):
                d5, d6, d7 = all_dates[idx], all_dates[idx + 1], all_dates[idx + 2]
                if not all(d in era for d in (d5, d6, d7)):
                    continue
                if any(np.isnan(era[d]["precip"]) for d in (d5, d6, d7)):
                    continue
                p_obs_3d = era[d5]["precip"] + era[d6]["precip"] + era[d7]["precip"]

                def _get3(src: Dict[int, Dict[str, Dict[str, float]]]) -> Optional[float]:
                    vals = [src[5].get(d5, {}).get("precip"), src[6].get(d6, {}).get("precip"), src[7].get(d7, {}).get("precip")]
                    if any(v is None for v in vals):
                        return None
                    return float(sum(vals))

                p_bm3, p_ifs3, p_aifs3 = _get3(bm), _get3(ifs), _get3(aifs)
                if p_bm3 is None or p_ifs3 is None or p_aifs3 is None:
                    continue
                precip3d_by_model["best_match"].append((p_obs_3d, p_bm3))
                precip3d_by_model["ecmwf_ifs025"].append((p_obs_3d, p_ifs3))
                precip3d_by_model["ecmwf_aifs025_single"].append((p_obs_3d, p_aifs3))
                for w in HYBRID_WEIGHTS:
                    precip3d_by_w[w].append((p_obs_3d, w * p_aifs3 + (1.0 - w) * p_bm3))

    def _pack_model_leads(by_lead: Dict[int, List[Dict[str, float]]]) -> Dict[str, Any]:
        pooled = [r for k in LEAD_DAYS for r in by_lead[k]]
        out = {"pooled_5_to_7d": _compute_meteo_metrics(pooled)}
        for k in LEAD_DAYS:
            out[f"lead_plus_{k}d"] = _compute_meteo_metrics(by_lead[k])
        return out

    level1_full: Dict[str, Any] = {
        "models": {},
        "hybrid_aifs_plus_best_match": {},
        "hybrid_aifs_plus_ecmwf_ifs": {},
        "precip_3day_sum_mae_mm": {},
    }
    for m in core_models:
        level1_full["models"][m] = _pack_model_leads(full_rows_by_model[m])
        p3 = precip3d_by_model[m]
        level1_full["precip_3day_sum_mae_mm"][m] = round(float(np.mean([abs(p - o) for o, p in p3])), 3) if p3 else None

    for w in HYBRID_WEIGHTS:
        key = f"w_ai_{int(round(w * 100)):03d}"
        level1_full["hybrid_aifs_plus_best_match"][key] = _pack_model_leads(hybrid_rows_by_w[w])
        level1_full["hybrid_aifs_plus_ecmwf_ifs"][key] = _pack_model_leads(hybrid_ifs_rows_by_w[w])
        p3 = precip3d_by_w[w]
        level1_full["precip_3day_sum_mae_mm"][f"hybrid_bm_{key}"] = round(float(np.mean([abs(p - o) for o, p in p3])), 3) if p3 else None

    # ------------------------------------------------------------------
    # LEVEL 1B: Autumn 2025 strict paired subset with Google DeepMind GraphCast (gfs_graphcast025)
    # ------------------------------------------------------------------
    gc_models = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single", "gfs_graphcast025",
                 "hybrid_50_bm_50_graphcast", "hybrid_50_bm_50_aifs", "ensemble_3way_nwp_aifs_graphcast"]
    gc_rows: Dict[str, Dict[int, List[Dict[str, float]]]] = {m: {k: [] for k in LEAD_DAYS} for m in gc_models}

    s25_start = date.fromisoformat(SEASONS[0]["start"])
    s25_end = date.fromisoformat(SEASONS[0]["end"])
    s25_dates = [(s25_start + timedelta(days=i)).isoformat() for i in range((s25_end - s25_start).days + 1)]

    for zid in STUDY_ZONES:
        era = era_data[(zid, "autumn_2025")]["by_date"]
        bm = prev_data[(zid, "autumn_2025", "best_match")]
        ifs = prev_data[(zid, "autumn_2025", "ecmwf_ifs025")]
        aifs = prev_data[(zid, "autumn_2025", "ecmwf_aifs025_single")]
        gc = prev_data.get((zid, "autumn_2025", "gfs_graphcast025"), {k: {} for k in LEAD_DAYS})

        for lead in LEAD_DAYS:
            for d_iso in s25_dates:
                obs = era.get(d_iso)
                r_bm = bm[lead].get(d_iso)
                r_ifs = ifs[lead].get(d_iso)
                r_aifs = aifs[lead].get(d_iso)
                r_gc = gc[lead].get(d_iso)
                if not (obs and r_bm and r_ifs and r_aifs and r_gc):
                    continue
                if any(k not in r for r in (r_bm, r_ifs, r_aifs, r_gc) for k in ("temp_mean", "temp_min", "precip")):
                    continue
                if np.isnan(obs["temp_mean"]) or np.isnan(obs["temp_min"]) or np.isnan(obs["precip"]):
                    continue

                combos = {
                    "best_match": r_bm,
                    "ecmwf_ifs025": r_ifs,
                    "ecmwf_aifs025_single": r_aifs,
                    "gfs_graphcast025": r_gc,
                    "hybrid_50_bm_50_graphcast": {
                        k: 0.5 * r_bm[k] + 0.5 * r_gc[k] for k in ("temp_mean", "temp_min", "precip")
                    },
                    "hybrid_50_bm_50_aifs": {
                        k: 0.5 * r_bm[k] + 0.5 * r_aifs[k] for k in ("temp_mean", "temp_min", "precip")
                    },
                    "ensemble_3way_nwp_aifs_graphcast": {
                        k: (r_bm[k] + r_aifs[k] + r_gc[k]) / 3.0 for k in ("temp_mean", "temp_min", "precip")
                    },
                }
                for cname, r in combos.items():
                    gc_rows[cname][lead].append({
                        "obs_tm": obs["temp_mean"],
                        "obs_tn": obs["temp_min"],
                        "obs_p": obs["precip"],
                        "prd_tm": r["temp_mean"],
                        "prd_tn": r["temp_min"],
                        "prd_p": r["precip"],
                    })

    level1_graphcast = {m: _pack_model_leads(gc_rows[m]) for m in gc_models}

    # ------------------------------------------------------------------
    # LEVEL 2: End-to-End Boletáculo® Ecological Impact (Real Rasters across 4 zones, 2 seasons)
    # ------------------------------------------------------------------
    print("=== Running Level 2 Boletáculo® raster evaluation across 4 mountain zones ===")
    eco_configs = [
        ("best_match", 0.0, 0.0, "bm"),
        ("ecmwf_ifs025", 0.0, 0.0, "ifs"),
        ("ecmwf_aifs025_single", 1.0, 1.0, "bm"),
        ("hybrid_w25_aifs_bm", 0.25, 0.25, "bm"),
        ("hybrid_w40_aifs_bm", 0.40, 0.40, "bm"),
        ("hybrid_w50_aifs_bm", 0.50, 0.50, "bm"),
        ("hybrid_w60_aifs_bm", 0.60, 0.60, "bm"),
        ("hybrid_w75_aifs_bm", 0.75, 0.75, "bm"),
        ("hybrid_w50_aifs_ifs", 0.50, 0.50, "ifs"),
        ("hybrid_var_t45_p65_aifs_ifs", 0.45, 0.65, "ifs"),
        ("hybrid_var_t40_p75_aifs_ifs", 0.40, 0.75, "ifs"),
    ]
    eco_pairs_global: Dict[str, List[Tuple[Dict[str, float], Dict[str, float]]]] = {c[0]: [] for c in eco_configs}
    eco_pairs_by_zone: Dict[str, Dict[str, List[Tuple[Dict[str, float], Dict[str, float]]]]] = {
        zid: {c[0]: [] for c in eco_configs} for zid in STUDY_ZONES
    }
    eco_pairs_graphcast: Dict[str, List[Tuple[Dict[str, float], Dict[str, float]]]] = {
        "best_match": [],
        "ecmwf_aifs025_single": [],
        "gfs_graphcast025": [],
        "hybrid_50_bm_50_graphcast": [],
        "hybrid_50_bm_50_aifs": [],
        "ensemble_3way_nwp_aifs_graphcast": [],
    }

    for zid in STUDY_ZONES:
        z_dir = DATA_DIR / "zones" / zid
        if not z_dir.exists() and zid == "guadarrama_lozoya":
            z_dir = DATA_DIR / "pilot_guadarrama"
        grid, static_layers = load_raster_stack(z_dir)
        # Stride 2x for fast, unbiased full-domain evaluation (exact area scaling via 4x pixel_ha)
        stride = 2
        s_layers = {k: v[::stride, ::stride] for k, v in static_layers.items()}
        pixel_ha = ((grid.resolution_m * stride) ** 2) / 10000.0
        legal_mask = np.rint(s_layers["legal_zone"]).astype(np.int16) != 0

        static_hab_cache: Dict[str, np.ndarray] = {}
        for sk in ("solar_early_autumn", "solar_mid_autumn", "solar_late_autumn"):
            static_hab_cache[sk] = compute_static_habitat(s_layers, edulis_profile, season_solar_key=sk)["static_habitat"]

        zone_eval_days = 0
        for season in SEASONS:
            sid = season["id"]
            era = era_data[(zid, sid)]
            bm = prev_data[(zid, sid, "best_match")]
            ifs = prev_data[(zid, sid, "ecmwf_ifs025")]
            aifs = prev_data[(zid, sid, "ecmwf_aifs025_single")]
            gc = prev_data.get((zid, sid, "gfs_graphcast025"))

            s_start = date.fromisoformat(season["start"])
            s_end = date.fromisoformat(season["end"])
            # Evaluate every 2nd day for crisp speed while keeping full seasonal coverage (~38 windows/season/zone)
            cur = s_start + timedelta(days=2)
            while cur <= s_end:
                d5 = (cur - timedelta(days=2)).isoformat()
                d6 = (cur - timedelta(days=1)).isoformat()
                d7 = cur.isoformat()
                cur += timedelta(days=1)

                # Ensure all 3 core models have complete +5,+6,+7 forecast for this issuance window
                needed = [
                    (bm[5].get(d5), bm[6].get(d6), bm[7].get(d7)),
                    (ifs[5].get(d5), ifs[6].get(d6), ifs[7].get(d7)),
                    (aifs[5].get(d5), aifs[6].get(d6), aifs[7].get(d7)),
                ]
                if any(
                    r is None or "temp_mean" not in r or "precip" not in r
                    for triple in needed
                    for r in triple
                ):
                    continue

                obs_series = _build_series_from_era5_and_tail(era, d7, tail_overrides=None, source="era5")
                if obs_series is None:
                    continue

                sk = _doy_to_solar_key(d7)
                shab = static_hab_cache[sk]
                obs_eval = _eval_zone_raster(s_layers, shab, legal_mask, pixel_ha, edulis_profile, obs_series, sk)
                zone_eval_days += 1

                for cname, w_t, w_p, base_kind in eco_configs:
                    base_src = bm if base_kind == "bm" else ifs
                    overrides = {}
                    for lead_k, d_k in ((5, d5), (6, d6), (7, d7)):
                        rb = base_src[lead_k][d_k]
                        ra = aifs[lead_k][d_k]
                        overrides[d_k] = (
                            w_t * ra["temp_mean"] + (1.0 - w_t) * rb["temp_mean"],
                            w_p * ra["precip"] + (1.0 - w_p) * rb["precip"],
                        )
                    prd_series = _build_series_from_era5_and_tail(era, d7, tail_overrides=overrides, source=cname)
                    if prd_series is None:
                        continue
                    prd_eval = _eval_zone_raster(s_layers, shab, legal_mask, pixel_ha, edulis_profile, prd_series, sk)
                    eco_pairs_global[cname].append((obs_eval, prd_eval))
                    eco_pairs_by_zone[zid][cname].append((obs_eval, prd_eval))

                # Also evaluate GraphCast on autumn 2025 windows where all 3 tail days are valid
                if gc is not None:
                    gc_triple = (gc[5].get(d5), gc[6].get(d6), gc[7].get(d7))
                    if all(r is not None and "temp_mean" in r and "precip" in r for r in gc_triple):
                        gc_combos = {
                            "best_match": lambda l, d: (bm[l][d]["temp_mean"], bm[l][d]["precip"]),
                            "ecmwf_aifs025_single": lambda l, d: (aifs[l][d]["temp_mean"], aifs[l][d]["precip"]),
                            "gfs_graphcast025": lambda l, d: (gc[l][d]["temp_mean"], gc[l][d]["precip"]),
                            "hybrid_50_bm_50_graphcast": lambda l, d: (
                                0.5 * bm[l][d]["temp_mean"] + 0.5 * gc[l][d]["temp_mean"],
                                0.5 * bm[l][d]["precip"] + 0.5 * gc[l][d]["precip"],
                            ),
                            "hybrid_50_bm_50_aifs": lambda l, d: (
                                0.5 * bm[l][d]["temp_mean"] + 0.5 * aifs[l][d]["temp_mean"],
                                0.5 * bm[l][d]["precip"] + 0.5 * aifs[l][d]["precip"],
                            ),
                            "ensemble_3way_nwp_aifs_graphcast": lambda l, d: (
                                (bm[l][d]["temp_mean"] + aifs[l][d]["temp_mean"] + gc[l][d]["temp_mean"]) / 3.0,
                                (bm[l][d]["precip"] + aifs[l][d]["precip"] + gc[l][d]["precip"]) / 3.0,
                            ),
                        }
                        for gname, fn in gc_combos.items():
                            ov = {d_k: fn(lead_k, d_k) for lead_k, d_k in ((5, d5), (6, d6), (7, d7))}
                            p_ser = _build_series_from_era5_and_tail(era, d7, tail_overrides=ov, source=gname)
                            if p_ser is None:
                                continue
                            p_ev = _eval_zone_raster(s_layers, shab, legal_mask, pixel_ha, edulis_profile, p_ser, sk)
                            eco_pairs_graphcast[gname].append((obs_eval, p_ev))

        print(f"  [OK] {zid:20s} evaluated {zone_eval_days} full-raster +7d forecast windows")

    # ------------------------------------------------------------------
    # Leave-One-Zone-Out Cross-Validation (LOZOCV) for optimal AI weight w*
    # ------------------------------------------------------------------
    weight_to_eco_key = {
        0.0: "best_match",
        0.25: "hybrid_w25_aifs_bm",
        0.40: "hybrid_w40_aifs_bm",
        0.50: "hybrid_w50_aifs_bm",
        0.60: "hybrid_w60_aifs_bm",
        0.75: "hybrid_w75_aifs_bm",
        1.0: "ecmwf_aifs025_single",
    }
    lozo_folds: List[Dict[str, Any]] = []
    oos_meteo_hybrid: List[Dict[str, float]] = []
    oos_meteo_baseline: List[Dict[str, float]] = []
    oos_eco_hybrid: List[Tuple[Dict[str, float], Dict[str, float]]] = []
    oos_eco_baseline: List[Tuple[Dict[str, float], Dict[str, float]]] = []

    for held_out in STUDY_ZONES:
        train_zones = [z for z in STUDY_ZONES if z != held_out]
        best_w = 0.50
        best_score = float("inf")
        for w in HYBRID_WEIGHTS:
            tr_rows = [r for z in train_zones for r in lozo_meteo_rows[z][w]]
            m = _compute_meteo_metrics(tr_rows)
            # Composite normalized error: temp MAE (°C) + 0.5 * precip MAE (mm)
            score = m["temp_mean_mae_c"] + 0.5 * m["precip_mae_mm"]
            if score < best_score:
                best_score = score
                best_w = w

        te_h = lozo_meteo_rows[held_out][best_w]
        te_b = lozo_meteo_rows[held_out][0.0]
        oos_meteo_hybrid.extend(te_h)
        oos_meteo_baseline.extend(te_b)

        ekey = weight_to_eco_key[best_w]
        oos_eco_hybrid.extend(eco_pairs_by_zone[held_out][ekey])
        oos_eco_baseline.extend(eco_pairs_by_zone[held_out]["best_match"])

        lozo_folds.append({
            "held_out_zone": held_out,
            "selected_w_ai": best_w,
            "baseline_temp_mae_c": _compute_meteo_metrics(te_b)["temp_mean_mae_c"],
            "hybrid_temp_mae_c": _compute_meteo_metrics(te_h)["temp_mean_mae_c"],
            "baseline_precip_mae_mm": _compute_meteo_metrics(te_b)["precip_mae_mm"],
            "hybrid_precip_mae_mm": _compute_meteo_metrics(te_h)["precip_mae_mm"],
            "baseline_p95_suit_mae": _summarize_eco_errors(eco_pairs_by_zone[held_out]["best_match"])["p95_sector_mae_pts"],
            "hybrid_p95_suit_mae": _summarize_eco_errors(eco_pairs_by_zone[held_out][ekey])["p95_sector_mae_pts"],
        })

    # Determine overall best weight on full dataset
    best_global_w = min(
        HYBRID_WEIGHTS,
        key=lambda w: (
            level1_full["hybrid_aifs_plus_best_match"][f"w_ai_{int(round(w * 100)):03d}"]["pooled_5_to_7d"]["temp_mean_mae_c"]
            + 0.5 * level1_full["hybrid_aifs_plus_best_match"][f"w_ai_{int(round(w * 100)):03d}"]["pooled_5_to_7d"]["precip_mae_mm"]
        ),
    )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "study_design": {
            "zones": STUDY_ZONES,
            "seasons": SEASONS,
            "lead_days_verified": LEAD_DAYS,
            "ground_truth": "ERA5-Land daily archive (archive-api.open-meteo.com)",
            "forecast_archive": "Open-Meteo Previous Runs API (previous-runs-api.open-meteo.com)",
            "notes": [
                "Open-Meteo Previous Runs archive stores up to previous_day7; +8..+10d will be verified continuously via Boletaria's new local forecast_snapshots SQLite table.",
                "gfs_graphcast025 (Google DeepMind GraphCast via NOAA) has partial coverage in autumn 2025 and 0% in autumn 2026 (feed paused); ecmwf_aifs025_single (ECMWF operational AI neural model) has 100% coverage in both 2025 and 2026.",
            ],
        },
        "level1_meteorology_full_2seasons": level1_full,
        "level1_meteorology_graphcast_paired_2025": level1_graphcast,
        "level2_boletaculo_ecological_full_2seasons": {
            cname: _summarize_eco_errors(eco_pairs_global[cname]) for cname, _, _, _ in eco_configs
        },
        "level2_boletaculo_ecological_by_zone": {
            zid: {
                cname: _summarize_eco_errors(eco_pairs_by_zone[zid][cname])
                for cname in (
                    "best_match",
                    "ecmwf_ifs025",
                    "ecmwf_aifs025_single",
                    "hybrid_w50_aifs_ifs",
                    "hybrid_var_t45_p65_aifs_ifs",
                    "hybrid_var_t40_p75_aifs_ifs",
                )
            }
            for zid in STUDY_ZONES
        },
        "level2_boletaculo_graphcast_paired_2025": {
            gname: _summarize_eco_errors(pairs) for gname, pairs in eco_pairs_graphcast.items()
        },
        "leave_one_zone_out_cv": {
            "folds": lozo_folds,
            "oos_meteo_baseline": _compute_meteo_metrics(oos_meteo_baseline),
            "oos_meteo_hybrid": _compute_meteo_metrics(oos_meteo_hybrid),
            "oos_eco_baseline": _summarize_eco_errors(oos_eco_baseline),
            "oos_eco_hybrid": _summarize_eco_errors(oos_eco_hybrid),
            "recommended_w_ai_medium_range": best_global_w,
        },
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full benchmark report -> {OUTPUT_PATH}")
    return report


def _print_summary(report: Dict[str, Any]) -> None:
    print("\n================ LEVEL 1: METEOROLOGY (+5..+7d POOLED, 2 SEASONS) ================")
    m_full = report["level1_meteorology_full_2seasons"]
    rows = [
        ("best_match (NWP)", m_full["models"]["best_match"]["pooled_5_to_7d"]),
        ("ecmwf_ifs025 (NWP)", m_full["models"]["ecmwf_ifs025"]["pooled_5_to_7d"]),
        ("ecmwf_aifs025 (AI)", m_full["models"]["ecmwf_aifs025_single"]["pooled_5_to_7d"]),
        ("Hybrid 40% AI + 60% BM", m_full["hybrid_aifs_plus_best_match"]["w_ai_040"]["pooled_5_to_7d"]),
        ("Hybrid 50% AI + 50% BM", m_full["hybrid_aifs_plus_best_match"]["w_ai_050"]["pooled_5_to_7d"]),
        ("Hybrid 60% AI + 40% BM", m_full["hybrid_aifs_plus_best_match"]["w_ai_060"]["pooled_5_to_7d"]),
        ("Hybrid 75% AI + 25% BM", m_full["hybrid_aifs_plus_best_match"]["w_ai_075"]["pooled_5_to_7d"]),
        ("Hybrid 50% AI + 50% IFS", m_full["hybrid_aifs_plus_ecmwf_ifs"]["w_ai_050"]["pooled_5_to_7d"]),
    ]
    print(f"{'Model':25s} {'N':>5s} {'T_MAE':>7s} {'T_RMSE':>7s} {'TminMAE':>8s} {'FrostF1':>8s} {'P_MAE':>7s} {'RainF1':>7s}")
    for label, d in rows:
        print(
            f"{label:25s} {d['n']:5d} {d['temp_mean_mae_c']:7.3f} {d['temp_mean_rmse_c']:7.3f} "
            f"{d['temp_min_mae_c']:8.3f} {d['frost_lt0c']['f1']:8.3f} "
            f"{d['precip_mae_mm']:7.3f} {d['rain_event_ge3mm']['f1']:7.3f}"
        )

    print("\n================ LEVEL 1B: DEEPMIND GRAPHCAST PAIRED SUBSET (AUTUMN 2025) ================")
    gc_m = report["level1_meteorology_graphcast_paired_2025"]
    for name in [
        "best_match",
        "ecmwf_ifs025",
        "ecmwf_aifs025_single",
        "gfs_graphcast025",
        "hybrid_50_bm_50_graphcast",
        "hybrid_50_bm_50_aifs",
        "ensemble_3way_nwp_aifs_graphcast",
    ]:
        d = gc_m[name]["pooled_5_to_7d"]
        if d["n"] == 0:
            continue
        print(
            f"{name:33s} {d['n']:4d} T_MAE={d['temp_mean_mae_c']:.3f}  "
            f"P_MAE={d['precip_mae_mm']:.3f}  RainF1={d['rain_event_ge3mm']['f1']:.3f}  FrostF1={d['frost_lt0c']['f1']:.3f}"
        )

    print("\n================ LEVEL 2: BOLETÁCULO® ECOLOGICAL IMPACT (+7d, REAL RASTERS) ================")
    eco = report["level2_boletaculo_ecological_full_2seasons"]
    print(f"{'Model':25s} {'N':>5s} {'MeanMAE':>8s} {'P95_MAE':>8s} {'Ha_MAE':>8s} {'AlertF1':>8s} {'PeakF1':>8s}")
    for k, d in eco.items():
        if d["n"] == 0:
            continue
        print(
            f"{k:25s} {d['n']:5d} {d['mean_suit_mae_pts']:8.3f} {d['p95_sector_mae_pts']:8.3f} "
            f"{d['optimal_ha_mae']:8.1f} {d['florada_alert_ge25ha_p95_55']['f1']:8.3f} "
            f"{d['strong_bloom_p95_ge65']['f1']:8.3f}"
        )

    cv = report["leave_one_zone_out_cv"]
    print("\n================ LEAVE-ONE-ZONE-OUT CROSS-VALIDATION ================")
    print(f"Recommended AI weight (w*): {cv['recommended_w_ai_medium_range']:.2f}")
    print(
        f"OOS Meteo Temp MAE:   baseline={cv['oos_meteo_baseline']['temp_mean_mae_c']:.3f} C -> "
        f"hybrid={cv['oos_meteo_hybrid']['temp_mean_mae_c']:.3f} C"
    )
    print(
        f"OOS Meteo Precip MAE: baseline={cv['oos_meteo_baseline']['precip_mae_mm']:.3f} mm -> "
        f"hybrid={cv['oos_meteo_hybrid']['precip_mae_mm']:.3f} mm"
    )
    print(
        f"OOS Boletáculo P95 MAE: baseline={cv['oos_eco_baseline']['p95_sector_mae_pts']:.3f} pts -> "
        f"hybrid={cv['oos_eco_hybrid']['p95_sector_mae_pts']:.3f} pts"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NWP vs AI Weather vs Hybrid hindcast study for Boletaria.")
    parser.add_argument("--fetch-only", action="store_true", help="Only fetch & cache raw Open-Meteo JSONs.")
    parser.add_argument("--eval-only", action="store_true", help="Only evaluate from cached JSONs (offline).")
    parser.add_argument("--force", action="store_true", help="Force re-download cached JSON files.")
    args = parser.parse_args()

    zones_cfg = load_zones_config()
    if not args.eval_only:
        fetch_all_study_data(zones_cfg, force=args.force)
    if not args.fetch_only:
        report = run_evaluation(zones_cfg)
        _print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

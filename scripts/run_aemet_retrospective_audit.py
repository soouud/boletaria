#!/usr/bin/env python3
"""Retrospective +1..+7 d forecast audit against REAL AEMET mountain station observations (all 8 zones).

Cross-references archived Open-Meteo Previous Runs forecasts (+1..+7 d) for:
  - best_match           (legacy NWP baseline)
  - ecmwf_ifs025         (ECMWF physical NWP 0.25 deg)
  - ecmwf_aifs025_single (ECMWF AI Forecasting System 0.25 deg)
  - boletaria_ensemble   (Production weights: 40/60 T_mean, 25/75 T_min, 75/25 Precip on +5..+7 d;
                          25% ramp on +4 d; pure IFS/NWP on +1..+3 d)

Directly against physical AEMET mountain station ground truth (28,888+ station-days archive +
weather_history.db live AEMET rows) across ALL 8 Boletaria comarcas and two full seasons:
  - autumn_2025: 2025-09-15 .. 2025-12-15 (92 days, autumn bloom + early winter frosts)
  - nov_dec_2026: 2026-11-16 .. 2026-12-20 (35 days, latest live AEMET observations)

Also measures per-station orographic precipitation multipliers & nocturnal cold-air pooling bias
(direct calibration inputs for Roadmap Point 3).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.weather.store import DEFAULT_WEATHER_DB

CACHE_DIR = DATA_DIR / "weather_cache" / "aemet_retro_audit"
AEMET_HIST_DIR = DATA_DIR / "weather_cache" / "aemet_historical"
OUTPUT_JSON = DATA_DIR / "validation" / "aemet_retrospective_audit.json"

PERIODS = [
    {"id": "autumn_2025", "start": "2025-09-15", "end": "2025-12-15"},
    {"id": "nov_dec_2026", "start": "2026-11-16", "end": "2026-12-20"},
]
MODELS = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single"]
LEADS = [1, 2, 3, 4, 5, 6, 7]


def _fetch_prev_runs_cached(
    cache_path: Path,
    lat: float,
    lon: float,
    start_iso: str,
    end_iso: str,
    force: bool = False,
) -> Dict[str, Any]:
    if cache_path.exists() and not force:
        return json.loads(cache_path.read_text(encoding="utf-8"))

    hourly_vars: List[str] = []
    for k in LEADS:
        hourly_vars.append(f"temperature_2m_previous_day{k}")
        hourly_vars.append(f"precipitation_previous_day{k}")

    url = "https://previous-runs-api.open-meteo.com/v1/forecast"
    params = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "start_date": start_iso,
        "end_date": end_iso,
        "hourly": ",".join(hourly_vars),
        "models": ",".join(MODELS),
        "timezone": "Europe/Madrid",
    }

    last_exc: Optional[Exception] = None
    for attempt in range(1, 5):
        try:
            resp = requests.get(url, params=params, timeout=75.0)
            if resp.status_code == 429 and attempt < 4:
                wait_s = 10.0 * attempt
                print(f"    [429] {cache_path.name} -> sleep {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)
                continue
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("error"):
                raise RuntimeError(str(payload.get("reason")))
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            tmp.replace(cache_path)
            time.sleep(1.2)
            return payload
        except Exception as exc:
            last_exc = exc
            wait_s = 3.0 * attempt
            print(f"    [retry {attempt}/4] {cache_path.name}: {exc} (sleep {wait_s:.0f}s)", flush=True)
            time.sleep(wait_s)
    raise RuntimeError(f"Failed fetching {cache_path.name}: {last_exc}")


def fetch_all(zones_cfg: Dict[str, Any], force: bool = False) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for per in PERIODS:
        pid = per["id"]
        print(f"=== Fetching Previous Runs (+1..+7 d) for {pid} ({per['start']} .. {per['end']}) ===", flush=True)
        for zid, zcfg in zones_cfg.items():
            lat = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
            lon = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)
            cpath = CACHE_DIR / f"prev17_{zid}_{pid}.json"
            already = cpath.exists() and not force
            _fetch_prev_runs_cached(cpath, lat, lon, per["start"], per["end"], force=force)
            tag = "CACHED" if already else "OK"
            print(f"  [{tag:6s}] {zid:20s} {pid}", flush=True)


def _load_aemet_ground_truth(zid: str, idema: str) -> Dict[str, Dict[str, float]]:
    """Load real physical AEMET station observations from aemet_historical + weather_history.db."""
    out: Dict[str, Dict[str, float]] = {}

    # 1. 2016-2025 AEMET historical station JSON
    hpath = AEMET_HIST_DIR / f"aemet_hist_{idema}_2010_2026.json"
    if hpath.exists():
        raw = json.loads(hpath.read_text(encoding="utf-8"))
        for d_iso, rec in raw.items():
            if not isinstance(rec, dict):
                continue
            entry: Dict[str, float] = {}
            if rec.get("temp_2m_c") is not None:
                entry["temp_2m_c"] = float(rec["temp_2m_c"])
            if rec.get("tmin_c") is not None:
                entry["temp_min_c"] = float(rec["tmin_c"])
            if rec.get("precip_mm") is not None:
                entry["precip_mm"] = max(0.0, float(rec["precip_mm"]))
            if entry:
                out[d_iso] = entry

    # 2. Recent 2026 live AEMET observations from SQLite weather_history.db
    if DEFAULT_WEATHER_DB.exists():
        with sqlite3.connect(str(DEFAULT_WEATHER_DB)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT date, temp_2m_c, temp_min_c, precip_mm, source
                FROM daily_weather
                WHERE zone_id = ? AND is_observed = 1 AND LOWER(source) LIKE '%aemet%'
                """,
                (zid,),
            ).fetchall()
            for r in rows:
                entry = {
                    "temp_2m_c": float(r["temp_2m_c"]),
                    "precip_mm": max(0.0, float(r["precip_mm"])),
                }
                if r["temp_min_c"] is not None:
                    entry["temp_min_c"] = float(r["temp_min_c"])
                out[str(r["date"])[:10]] = entry

    return out


def _aggregate_daily_from_prev_runs(
    payload: Dict[str, Any],
    station_elev_m: float,
) -> Dict[str, Dict[int, Dict[str, Dict[str, float]]]]:
    """Parse hourly Previous Runs payload into {model: {lead: {date: {temp_2m_c, temp_min_c, precip_mm}}}}.

    Applies exact production altitude lapse (-0.0065 C/m) from model grid elevation to AEMET station elevation.
    """
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    model_elev = float(payload.get("elevation", station_elev_m))
    lapse_c = -0.0065 * (station_elev_m - model_elev)

    # Group hour indices by YYYY-MM-DD
    idx_by_date: Dict[str, List[int]] = defaultdict(list)
    for i, ts in enumerate(times):
        idx_by_date[str(ts)[:10]].append(i)

    out: Dict[str, Dict[int, Dict[str, Dict[str, float]]]] = {m: {k: {} for k in LEADS} for m in MODELS}
    for m in MODELS:
        for k in LEADS:
            t_key = f"temperature_2m_previous_day{k}_{m}"
            p_key = f"precipitation_previous_day{k}_{m}"
            t_arr = hourly.get(t_key) or []
            p_arr = hourly.get(p_key) or []
            if not t_arr or not p_arr:
                continue
            for d_iso, idxs in idx_by_date.items():
                if len(idxs) < 20:
                    continue
                t_vals = [float(t_arr[i]) for i in idxs if i < len(t_arr) and t_arr[i] is not None]
                p_vals = [max(0.0, float(p_arr[i])) for i in idxs if i < len(p_arr) and p_arr[i] is not None]
                if len(t_vals) >= 18 and len(p_vals) >= 18:
                    out[m][k][d_iso] = {
                        "temp_2m_c": float(np.mean(t_vals)) + lapse_c,
                        "temp_min_c": float(np.min(t_vals)) + lapse_c,
                        "precip_mm": float(np.sum(p_vals)),
                    }
    return out


def _err_stats(pairs: List[Tuple[float, float]]) -> Dict[str, Any]:
    if not pairs:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    diffs = np.array([p - o for p, o in pairs], dtype=np.float64)
    return {
        "n": int(len(pairs)),
        "mae": round(float(np.mean(np.abs(diffs))), 3),
        "rmse": round(float(np.sqrt(np.mean(diffs * diffs))), 3),
        "bias": round(float(np.mean(diffs)), 3),
    }


def _bin_stats(pairs: List[Tuple[bool, bool]]) -> Dict[str, Any]:
    tp = fp = fn = tn = 0
    for pred, obs in pairs:
        if pred and obs:
            tp += 1
        elif pred and not obs:
            fp += 1
        elif not pred and obs:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) > 0 else None
    rec = tp / (tp + fn) if (tp + fn) > 0 else None
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec is not None and rec is not None and (prec + rec) > 0) else (0.0 if (tp + fp + fn) > 0 else None)
    return {
        "n": tp + fp + fn + tn,
        "obs_pos": tp + fn,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 3) if prec is not None else None,
        "recall": round(rec, 3) if rec is not None else None,
        "f1": round(f1, 3) if f1 is not None else None,
    }


def _summarize_model_records(recs: List[Dict[str, float]]) -> Dict[str, Any]:
    t_pairs = [(r["fc_t"], r["obs_t"]) for r in recs if "obs_t" in r]
    tn_pairs = [(r["fc_tn"], r["obs_tn"]) for r in recs if "obs_tn" in r]
    frost_pairs = [(r["fc_tn"] <= 0.0, r["obs_tn"] <= 0.0) for r in recs if "obs_tn" in r]
    p_pairs = [(r["fc_p"], r["obs_p"]) for r in recs if "obs_p" in r]
    rain_pairs = [(r["fc_p"] >= 3.0, r["obs_p"] >= 3.0) for r in recs if "obs_p" in r]
    obs_p_sum = sum(o for _, o in p_pairs)
    fc_p_sum = sum(p for p, _ in p_pairs)
    oro_ratio = round(obs_p_sum / fc_p_sum, 3) if fc_p_sum > 10.0 else None
    return {
        "n": len(recs),
        "temp_mean": _err_stats(t_pairs),
        "temp_min": _err_stats(tn_pairs),
        "frost_le0c": _bin_stats(frost_pairs),
        "precip_mm": _err_stats(p_pairs),
        "rain_ge3mm": _bin_stats(rain_pairs),
        "obs_precip_total_mm": round(obs_p_sum, 1),
        "fc_precip_total_mm": round(fc_p_sum, 1),
        "orographic_rain_ratio": oro_ratio,
    }


def evaluate_all(zones_cfg: Dict[str, Any]) -> Dict[str, Any]:
    all_models = ["best_match", "ecmwf_ifs025", "ecmwf_aifs025_single", "boletaria_ensemble"]

    by_model_lead: Dict[str, Dict[int, List[Dict[str, float]]]] = {
        m: {k: [] for k in LEADS} for m in all_models
    }
    by_model_med: Dict[str, List[Dict[str, float]]] = {m: [] for m in all_models}
    by_model_short: Dict[str, List[Dict[str, float]]] = {m: [] for m in all_models}
    by_zone_med: Dict[str, Dict[str, List[Dict[str, float]]]] = {
        zid: {m: [] for m in all_models} for zid in zones_cfg
    }
    by_zone_all: Dict[str, Dict[str, List[Dict[str, float]]]] = {
        zid: {m: [] for m in all_models} for zid in zones_cfg
    }

    station_meta: Dict[str, Any] = {}
    for zid, zcfg in zones_cfg.items():
        st = zcfg.ref_station or {}
        idema = str(st.get("idema", ""))
        st_name = str(st.get("name", zid))
        st_elev = float(st.get("elev_m", 1159.0))
        aemet_gt = _load_aemet_ground_truth(zid, idema)
        station_meta[zid] = {
            "name": zcfg.short_name,
            "province": zcfg.province,
            "station_name": st_name,
            "idema": idema,
            "elev_m": st_elev,
        }

        for per in PERIODS:
            cpath = CACHE_DIR / f"prev17_{zid}_{per['id']}.json"
            if not cpath.exists():
                continue
            payload = json.loads(cpath.read_text(encoding="utf-8"))
            fc_daily = _aggregate_daily_from_prev_runs(payload, station_elev_m=st_elev)

            for k in LEADS:
                # Only evaluate dates where all 3 base models AND AEMET ground truth exist (fair paired sample)
                common_dates = (
                    set(fc_daily["best_match"][k].keys())
                    & set(fc_daily["ecmwf_ifs025"][k].keys())
                    & set(fc_daily["ecmwf_aifs025_single"][k].keys())
                    & set(aemet_gt.keys())
                )
                for d_iso in sorted(common_dates):
                    gt = aemet_gt[d_iso]
                    bm = fc_daily["best_match"][k][d_iso]
                    ifs = fc_daily["ecmwf_ifs025"][k][d_iso]
                    aifs = fc_daily["ecmwf_aifs025_single"][k][d_iso]

                    # Production Boletaria Ensemble:
                    # +1..+3 d: high-res local NWP (best_match)
                    # +4 d: 25% ramp into medium-range ensemble
                    # +5..+7 d: 40% T_mean, 25% T_min, 75% Precip (AIFS/IFS)
                    ens_med_t = 0.60 * ifs["temp_2m_c"] + 0.40 * aifs["temp_2m_c"]
                    ens_med_tn = 0.75 * ifs["temp_min_c"] + 0.25 * aifs["temp_min_c"]
                    ens_med_p = 0.25 * ifs["precip_mm"] + 0.75 * aifs["precip_mm"]
                    if k <= 3:
                        ens_t, ens_tn, ens_p = bm["temp_2m_c"], bm["temp_min_c"], bm["precip_mm"]
                    elif k == 4:
                        ens_t = 0.75 * bm["temp_2m_c"] + 0.25 * ens_med_t
                        ens_tn = 0.75 * bm["temp_min_c"] + 0.25 * ens_med_tn
                        ens_p = 0.75 * bm["precip_mm"] + 0.25 * ens_med_p
                    else:
                        ens_t, ens_tn, ens_p = ens_med_t, ens_med_tn, ens_med_p
                    ens = {"temp_2m_c": ens_t, "temp_min_c": ens_tn, "precip_mm": ens_p}

                    model_preds = {
                        "best_match": bm,
                        "ecmwf_ifs025": ifs,
                        "ecmwf_aifs025_single": aifs,
                        "boletaria_ensemble": ens,
                    }
                    for m_name, pred in model_preds.items():
                        rec: Dict[str, float] = {
                            "fc_t": pred["temp_2m_c"],
                            "fc_tn": pred["temp_min_c"],
                            "fc_p": pred["precip_mm"],
                        }
                        if "temp_2m_c" in gt:
                            rec["obs_t"] = gt["temp_2m_c"]
                        if "temp_min_c" in gt:
                            rec["obs_tn"] = gt["temp_min_c"]
                        if "precip_mm" in gt:
                            rec["obs_p"] = gt["precip_mm"]

                        by_model_lead[m_name][k].append(rec)
                        by_zone_all[zid][m_name].append(rec)
                        if k <= 3:
                            by_model_short[m_name].append(rec)
                        if k >= 5:
                            by_model_med[m_name].append(rec)
                            by_zone_med[zid][m_name].append(rec)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "periods": PERIODS,
        "n_zones": len(zones_cfg),
        "leads": LEADS,
        "ground_truth": "Physical AEMET mountain stations (8 IDEMA stations, lapse-matched to station elevation)",
        "ensemble_weights_medium_range": {"temp_mean_aifs": 0.40, "temp_min_aifs": 0.25, "precip_aifs": 0.75},
        "summary_short_1_3d": {m: _summarize_model_records(by_model_short[m]) for m in all_models},
        "summary_medium_5_7d": {m: _summarize_model_records(by_model_med[m]) for m in all_models},
        "by_lead": {
            f"+{k}d": {m: _summarize_model_records(by_model_lead[m][k]) for m in all_models}
            for k in LEADS
        },
        "by_zone_medium_5_7d": {
            zid: {
                "meta": station_meta[zid],
                "models": {m: _summarize_model_records(by_zone_med[zid][m]) for m in all_models},
            }
            for zid in zones_cfg
        },
        "by_zone_all_1_7d": {
            zid: {
                "meta": station_meta[zid],
                "models": {m: _summarize_model_records(by_zone_all[zid][m]) for m in all_models},
            }
            for zid in zones_cfg
        },
    }
    return report


def _print_report(rep: Dict[str, Any]) -> None:
    med = rep["summary_medium_5_7d"]
    print("\n=== AUDITORÍA RETROSPECTIVA (+5..+7 d) CONTRA 8 ESTACIONES AEMET REALES ===")
    for m, st in med.items():
        print(
            f"  {m:22s} (n={st['n']:4d}) | "
            f"T_med MAE={st['temp_mean']['mae']:.3f}°C (bias={st['temp_mean']['bias']:+.2f}) | "
            f"T_min MAE={st['temp_min']['mae']:.3f}°C (bias={st['temp_min']['bias']:+.2f}, Frost F1={st['frost_le0c']['f1']:.3f}) | "
            f"Precip MAE={st['precip_mm']['mae']:.3f}mm (Rain F1={st['rain_ge3mm']['f1']:.3f})"
        )
    print("\n=== POR COMARCA (+5..+7 d · Boletaria Ensemble vs. Estación AEMET) ===")
    for zid, zdata in rep["by_zone_medium_5_7d"].items():
        meta = zdata["meta"]
        ens = zdata["models"]["boletaria_ensemble"]
        bm = zdata["models"]["best_match"]
        print(
            f"  {meta['name']:18s} ({meta['idema']:5s}) | "
            f"T_med MAE: {bm['temp_mean']['mae']:.2f}->{ens['temp_mean']['mae']:.2f}°C | "
            f"T_min bias={ens['temp_min']['bias']:+.2f}°C (Frost F1={ens['frost_le0c']['f1']}) | "
            f"P MAE: {bm['precip_mm']['mae']:.2f}->{ens['precip_mm']['mae']:.2f}mm | "
            f"Factor orog. AEMET/FC={ens['orographic_rain_ratio']}x"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrospective +1..+7 d audit against real AEMET stations.")
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument("--eval-only", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    zones_cfg = load_zones_config()
    if not args.eval_only:
        fetch_all(zones_cfg, force=args.force)
    if not args.fetch_only:
        rep = evaluate_all(zones_cfg)
        OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT_JSON.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        _print_report(rep)
        print(f"\nSaved -> {OUTPUT_JSON}")


if __name__ == "__main__":
    main()

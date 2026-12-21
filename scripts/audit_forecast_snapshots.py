#!/usr/bin/env python3
"""Continuous self-auditing of Boletaria forecast_snapshots (+1..+14 d) vs. observed weather.

Cross-references historical `forecast_snapshots` stored in `data/weather_history.db`
against consolidated observed rows (`daily_weather.is_observed = 1`), computing:
  - Per-lead (+1..+14 d) and per-horizon-band (+1..+3 d, +4..+7 d, +8..+10 d, +11..+14 d)
    MAE, RMSE, and Bias for:
      * temp_2m_c (daily mean air temperature)
      * temp_min_c (daily nocturnal minimum temperature) + frost (<= 0 C) Precision/Recall/F1
      * precip_mm (daily precipitation) + rain event (>= 3 mm) Precision/Recall/F1
      * soil_temp_c (0-7 cm soil temperature)
      * soil_moisture (volumetric soil moisture)
  - Per-zone summary breakdown and AEMET observation share.
  - Snapshot inventory & readiness tracker for verifying +8..+10 d live horizons.

Writes a clean JSON report to `data/validation/live_forecast_audit.json`.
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
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.config import DATA_DIR
from boletus_madrid.weather.store import DEFAULT_WEATHER_DB


DEFAULT_OUTPUT = DATA_DIR / "validation" / "live_forecast_audit.json"


def _err_metrics(pairs: List[Tuple[float, float]]) -> Dict[str, Any]:
    """Compute n, MAE, RMSE, and Bias (pred - obs) from [(pred, obs), ...]."""
    if not pairs:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    n = len(pairs)
    diffs = [p - o for p, o in pairs]
    abs_diffs = [abs(d) for d in diffs]
    sq_diffs = [d * d for d in diffs]
    return {
        "n": n,
        "mae": round(sum(abs_diffs) / n, 4),
        "rmse": round(math.sqrt(sum(sq_diffs) / n), 4),
        "bias": round(sum(diffs) / n, 4),
    }


def _binary_metrics(pairs: List[Tuple[bool, bool]]) -> Dict[str, Any]:
    """Compute Precision, Recall, F1, and confusion counts from [(pred_bool, obs_bool), ...]."""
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
    if prec is not None and rec is not None and (prec + rec) > 0:
        f1: Optional[float] = 2.0 * prec * rec / (prec + rec)
    elif (tp + fp + fn) == 0:
        f1 = None
    else:
        f1 = 0.0
    return {
        "n": tp + fp + fn + tn,
        "obs_positives": tp + fn,
        "pred_positives": tp + fp,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4) if prec is not None else None,
        "recall": round(rec, 4) if rec is not None else None,
        "f1": round(f1, 4) if f1 is not None else None,
    }


def _summarize_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    tmean_pairs: List[Tuple[float, float]] = []
    tmin_pairs: List[Tuple[float, float]] = []
    frost_pairs: List[Tuple[bool, bool]] = []
    precip_pairs: List[Tuple[float, float]] = []
    rain_pairs: List[Tuple[bool, bool]] = []
    tsoil_pairs: List[Tuple[float, float]] = []
    sm_pairs: List[Tuple[float, float]] = []
    aemet_obs_count = 0

    for r in rows:
        if "aemet" in str(r.get("obs_source") or "").lower():
            aemet_obs_count += 1
        tmean_pairs.append((float(r["fc_temp_2m_c"]), float(r["obs_temp_2m_c"])))
        precip_pairs.append((float(r["fc_precip_mm"]), float(r["obs_precip_mm"])))
        rain_pairs.append((float(r["fc_precip_mm"]) >= 3.0, float(r["obs_precip_mm"]) >= 3.0))
        tsoil_pairs.append((float(r["fc_soil_temp_c"]), float(r["obs_soil_temp_c"])))
        sm_pairs.append((float(r["fc_soil_moisture"]), float(r["obs_soil_moisture"])))

        if r["fc_temp_min_c"] is not None and r["obs_temp_min_c"] is not None:
            fc_tn = float(r["fc_temp_min_c"])
            obs_tn = float(r["obs_temp_min_c"])
            tmin_pairs.append((fc_tn, obs_tn))
            frost_pairs.append((fc_tn <= 0.0, obs_tn <= 0.0))

    n_total = len(rows)
    return {
        "n_pairs": n_total,
        "aemet_obs_share_pct": round(100.0 * aemet_obs_count / n_total, 1) if n_total else 0.0,
        "temp_2m_c": _err_metrics(tmean_pairs),
        "temp_min_c": _err_metrics(tmin_pairs),
        "frost_le0c": _binary_metrics(frost_pairs),
        "precip_mm": _err_metrics(precip_pairs),
        "rain_ge3mm": _binary_metrics(rain_pairs),
        "soil_temp_c": _err_metrics(tsoil_pairs),
        "soil_moisture": _err_metrics(sm_pairs),
    }


def _lead_band(lead_days: int) -> str:
    if lead_days <= 3:
        return "short_1_3d"
    if lead_days <= 7:
        return "mid_4_7d"
    if lead_days <= 10:
        return "extended_8_10d"
    return "long_11_14d"


def run_audit(
    db_path: Path = DEFAULT_WEATHER_DB,
    min_lead: int = 1,
    max_lead: int = 14,
) -> Dict[str, Any]:
    """Audit all matched forecast_snapshots against observed daily_weather rows."""
    db_path = Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"Weather history database not found: {db_path}")

    with sqlite3.connect(str(db_path), timeout=15.0) as conn:
        conn.row_factory = sqlite3.Row

        # Ensure optional temp_min_c column check works cleanly on older schemas too
        dw_cols = {r["name"] for r in conn.execute("PRAGMA table_info(daily_weather)").fetchall()}
        fs_cols = {r["name"] for r in conn.execute("PRAGMA table_info(forecast_snapshots)").fetchall()}
        obs_tmin_expr = "o.temp_min_c" if "temp_min_c" in dw_cols else "NULL"
        fc_tmin_expr = "f.temp_min_c" if "temp_min_c" in fs_cols else "NULL"

        # 1. Inventory of stored snapshots & observations
        inv_snap = conn.execute(
            """
            SELECT
                COUNT(*) AS total_snapshots,
                COUNT(DISTINCT zone_id) AS zones_with_snapshots,
                COUNT(DISTINCT issued_date) AS distinct_issue_dates,
                MIN(issued_date) AS first_issued_date,
                MAX(issued_date) AS latest_issued_date,
                MAX(target_date) AS furthest_target_date
            FROM forecast_snapshots
            WHERE lead_days BETWEEN ? AND ?
            """,
            (min_lead, max_lead),
        ).fetchone()

        inv_obs = conn.execute(
            """
            SELECT
                COUNT(*) AS total_observed_rows,
                COUNT(DISTINCT zone_id) AS zones_with_observed,
                MIN(date) AS min_obs_date,
                MAX(date) AS max_obs_date,
                SUM(CASE WHEN LOWER(source) LIKE '%aemet%' THEN 1 ELSE 0 END) AS aemet_obs_rows,
                SUM(CASE WHEN temp_min_c IS NOT NULL THEN 1 ELSE 0 END) AS obs_rows_with_tmin
            FROM daily_weather
            WHERE is_observed = 1
            """
        ).fetchone() if "temp_min_c" in dw_cols else conn.execute(
            """
            SELECT
                COUNT(*) AS total_observed_rows,
                COUNT(DISTINCT zone_id) AS zones_with_observed,
                MIN(date) AS min_obs_date,
                MAX(date) AS max_obs_date,
                SUM(CASE WHEN LOWER(source) LIKE '%aemet%' THEN 1 ELSE 0 END) AS aemet_obs_rows,
                0 AS obs_rows_with_tmin
            FROM daily_weather
            WHERE is_observed = 1
            """
        ).fetchone()

        pending_by_lead_rows = conn.execute(
            """
            SELECT
                f.lead_days,
                COUNT(*) AS total_snapshots,
                SUM(CASE WHEN o.date IS NOT NULL THEN 1 ELSE 0 END) AS verified_pairs,
                SUM(CASE WHEN o.date IS NULL THEN 1 ELSE 0 END) AS pending_pairs
            FROM forecast_snapshots f
            LEFT JOIN daily_weather o
                ON o.zone_id = f.zone_id
               AND o.date = f.target_date
               AND o.is_observed = 1
            WHERE f.lead_days BETWEEN ? AND ?
            GROUP BY f.lead_days
            ORDER BY f.lead_days ASC
            """,
            (min_lead, max_lead),
        ).fetchall()

        # 2. Fetch all verified (forecast_snapshot, observed_row) pairs
        matched_rows = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT
                    f.zone_id,
                    f.issued_date,
                    f.target_date,
                    f.lead_days,
                    f.source AS fc_source,
                    o.source AS obs_source,
                    f.temp_2m_c AS fc_temp_2m_c,
                    o.temp_2m_c AS obs_temp_2m_c,
                    {fc_tmin_expr} AS fc_temp_min_c,
                    {obs_tmin_expr} AS obs_temp_min_c,
                    f.precip_mm AS fc_precip_mm,
                    o.precip_mm AS obs_precip_mm,
                    f.soil_temp_c AS fc_soil_temp_c,
                    o.soil_temp_c AS obs_soil_temp_c,
                    f.soil_moisture AS fc_soil_moisture,
                    o.soil_moisture AS obs_soil_moisture
                FROM forecast_snapshots f
                INNER JOIN daily_weather o
                    ON o.zone_id = f.zone_id
                   AND o.date = f.target_date
                   AND o.is_observed = 1
                WHERE f.lead_days BETWEEN ? AND ?
                ORDER BY f.lead_days ASC, f.target_date ASC, f.zone_id ASC
                """,
                (min_lead, max_lead),
            ).fetchall()
        ]

    by_lead: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    by_band: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_zone: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in matched_rows:
        ld = int(row["lead_days"])
        by_lead[ld].append(row)
        by_band[_lead_band(ld)].append(row)
        by_zone[str(row["zone_id"])].append(row)

    lead_summary = {
        f"+{ld}d": _summarize_rows(by_lead[ld])
        for ld in sorted(by_lead.keys())
    }
    band_summary = {
        band: _summarize_rows(by_band[band])
        for band in ("short_1_3d", "mid_4_7d", "extended_8_10d", "long_11_14d")
        if by_band.get(band)
    }
    zone_summary = {
        zid: _summarize_rows(by_zone[zid])
        for zid in sorted(by_zone.keys())
    }

    inventory_by_lead = {
        f"+{int(r['lead_days'])}d": {
            "total_snapshots": int(r["total_snapshots"]),
            "verified_pairs": int(r["verified_pairs"] or 0),
            "pending_pairs": int(r["pending_pairs"] or 0),
        }
        for r in pending_by_lead_rows
    }

    ext_verified = len(by_band.get("extended_8_10d", []))
    total_obs_rows = int(inv_obs["total_observed_rows"] or 0)
    aemet_obs_rows = int(inv_obs["aemet_obs_rows"] or 0)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "db_path": str(db_path),
        "lead_range": [min_lead, max_lead],
        "inventory": {
            "total_snapshots": int(inv_snap["total_snapshots"] or 0),
            "zones_with_snapshots": int(inv_snap["zones_with_snapshots"] or 0),
            "distinct_issue_dates": int(inv_snap["distinct_issue_dates"] or 0),
            "first_issued_date": inv_snap["first_issued_date"],
            "latest_issued_date": inv_snap["latest_issued_date"],
            "furthest_target_date": inv_snap["furthest_target_date"],
            "total_observed_rows": total_obs_rows,
            "zones_with_observed": int(inv_obs["zones_with_observed"] or 0),
            "min_obs_date": inv_obs["min_obs_date"],
            "max_obs_date": inv_obs["max_obs_date"],
            "aemet_obs_rows": aemet_obs_rows,
            "aemet_obs_share_pct": round(100.0 * aemet_obs_rows / total_obs_rows, 1) if total_obs_rows else 0.0,
            "obs_rows_with_tmin": int(inv_obs["obs_rows_with_tmin"] or 0),
            "by_lead": inventory_by_lead,
        },
        "readiness_extended_8_10d": {
            "verified_pairs": ext_verified,
            "recommended_min_pairs": 120,
            "ready_for_weight_recalibration": ext_verified >= 120,
            "note": (
                "Suficientes pares verificados en +8..+10 d para recalibración fina."
                if ext_verified >= 120
                else "Acumulando snapshots diarios: cada día de sincronización consolidará nuevos pares +1..+14 d al llegar su fecha objetivo."
            ),
        },
        "overall": _summarize_rows(matched_rows),
        "by_band": band_summary,
        "by_lead": lead_summary,
        "by_zone": zone_summary,
    }
    return report


def _print_summary(report: Dict[str, Any]) -> None:
    inv = report["inventory"]
    ov = report["overall"]
    print(f"=== Boletaria Live Forecast Audit ({report['generated_at'][:19]}Z) ===")
    print(
        f"Snapshots: {inv['total_snapshots']} ({inv['distinct_issue_dates']} días emitidos, "
        f"{inv['zones_with_snapshots']} comarcas, {inv['first_issued_date']} -> {inv['latest_issued_date']})"
    )
    print(
        f"Observados: {inv['total_observed_rows']} filas ({inv['min_obs_date']} -> {inv['max_obs_date']}), "
        f"AEMET={inv['aemet_obs_share_pct']}% ({inv['aemet_obs_rows']}), con T_min={inv['obs_rows_with_tmin']}"
    )
    print(f"Pares verificados (+1..+14 d): {ov['n_pairs']}")
    if ov["n_pairs"] > 0:
        print(
            f"  Global -> T_media MAE={ov['temp_2m_c']['mae']} °C (bias={ov['temp_2m_c']['bias']}), "
            f"T_min MAE={ov['temp_min_c']['mae']} °C (F1 helada={ov['frost_le0c']['f1']}), "
            f"Precip MAE={ov['precip_mm']['mae']} mm (F1 lluvia>=3mm={ov['rain_ge3mm']['f1']})"
        )
        for band, m in report["by_band"].items():
            print(
                f"  Band {band:15s} (n={m['n_pairs']:4d}) -> "
                f"T_med MAE={m['temp_2m_c']['mae']} °C | T_min MAE={m['temp_min_c']['mae']} °C | "
                f"Precip MAE={m['precip_mm']['mae']} mm | T_suelo MAE={m['soil_temp_c']['mae']} °C"
            )
    else:
        print("  Aún no hay snapshots cuya fecha objetivo haya pasado a estado observado.")
        print(f"  Estado +8..+10 d: {report['readiness_extended_8_10d']['note']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Boletaria forecast_snapshots against observed daily_weather.")
    parser.add_argument("--db", type=Path, default=DEFAULT_WEATHER_DB, help="Path to SQLite weather_history.db.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT, help="Output JSON report path.")
    parser.add_argument("--min-lead", type=int, default=1, help="Minimum lead day to audit (default: 1).")
    parser.add_argument("--max-lead", type=int, default=14, help="Maximum lead day to audit (default: 14).")
    parser.add_argument("--quiet", action="store_true", help="Suppress human-readable stdout summary.")
    args = parser.parse_args()

    report = run_audit(db_path=args.db, min_lead=args.min_lead, max_lead=args.max_lead)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.quiet:
        _print_summary(report)
        print(f"Report saved -> {args.out}")


if __name__ == "__main__":
    main()

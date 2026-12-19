#!/usr/bin/env python3
"""Evaluate Boletáculo suitability model against real GBIF occurrences in Soria & Segovia (CyL)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
import numpy as np

from boletus_madrid.config import DATA_DIR
from boletus_madrid.model.engine import MultiZoneEngine

RAW_PATH = DATA_DIR / "raw" / "ml_cyl_boletus_occurrences.json"
OUT_PATH = DATA_DIR / "validation" / "cyl_gbif_validation.json"
TARGET_ZONES = ("soria_pinar_grande", "soria_urbion", "segovia_montes", "avila_gredos")


def _roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    pos = y_score[y_true == 1]
    neg = y_score[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    # Mann-Whitney U statistic (exact, handles ties as 0.5)
    diff = pos[:, None] - neg[None, :]
    return float((np.sum(diff > 0) + 0.5 * np.sum(diff == 0)) / (len(pos) * len(neg)))


def _pr_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    order = np.argsort(-y_score)
    yt = y_true[order]
    n_pos = int(np.sum(yt == 1))
    if n_pos == 0:
        return float("nan")
    tp = np.cumsum(yt == 1)
    prec = tp / np.arange(1, len(yt) + 1)
    return float(np.sum(prec[yt == 1]) / n_pos)


def _eval_point(eng: MultiZoneEngine, zone_id: str, lon: float, lat: float, species: str, dt: str) -> dict:
    res = eng.inspect_point(
        lon=lon,
        lat=lat,
        species=species,
        target_date=dt,
        scenario="climatology",
        use_live_weather=False,
        zone_id=zone_id,
    )
    scores = res.get("scores") or {}
    return {
        "final": float(scores.get("final_suitability_pct", 0.0)),
        "static": float(scores.get("static_habitat_pct", 0.0)),
        "dynamic": float(scores.get("dynamic_fruiting_pct", 0.0)),
        "harvest_allowed": bool((res.get("legal") or {}).get("harvest_allowed", True)),
    }


def main() -> None:
    if not RAW_PATH.exists():
        raise SystemExit(f"No encontrado {RAW_PATH}")
    records = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    eng = MultiZoneEngine()
    # Dynamically assign zone_id from current zones_cfg bboxes (includes avila_gredos & updated bboxes)
    in_zone = []
    for r in records:
        if r.get("species") not in ("edulis", "pinophilus", "aereus", "reticulatus"):
            continue
        lat, lon = r.get("lat"), r.get("lon")
        if lat is None or lon is None:
            continue
        lat_f, lon_f = float(lat), float(lon)
        matched_zid = None
        for zid in TARGET_ZONES:
            b = eng.zones_cfg[zid].bbox_wgs84
            if b.min_lon <= lon_f <= b.max_lon and b.min_lat <= lat_f <= b.max_lat:
                matched_zid = zid
                break
        if matched_zid:
            rc = dict(r)
            rc["zone_id"] = matched_zid
            in_zone.append(rc)
    print(f"Citas reales GBIF dentro de las 4 comarcas CyL: {len(in_zone)}")
    rng = np.random.default_rng(42)

    # 1) Evaluate presences
    pos_rows = []
    for r in in_zone:
        zid = r["zone_id"]
        sp = r["species"]
        dt = r.get("event_date")
        if not dt or len(dt) < 10:
            m = int(r.get("month") or 10)
            dt = f"2024-{m:02d}-15"
        else:
            # Use climatology month/day cleanly
            dt = dt[:10]
        sc = _eval_point(eng, zid, float(r["lon"]), float(r["lat"]), sp, dt)
        pos_rows.append({"zone_id": zid, "species": sp, "date": dt, "lat": r["lat"], "lon": r["lon"], **sc})

    # 2) Build two background sets (5x pseudo-absences per presence):
    #    a) Spatio-temporal background: random points in same zone & random day of year (tests full S = H x F)
    #    b) Spatial-only background: random points in same zone on the SAME date (tests pure habitat H)
    bg_st_rows = []
    bg_sp_rows = []
    for pr in pos_rows:
        zid = pr["zone_id"]
        sp = pr["species"]
        b = eng.zones_cfg[zid].bbox_wgs84
        for _ in range(5):
            rlon = float(rng.uniform(b.min_lon, b.max_lon))
            rlat = float(rng.uniform(b.min_lat, b.max_lat))
            # Same-date spatial background
            bg_sp = _eval_point(eng, zid, rlon, rlat, sp, pr["date"])
            bg_sp_rows.append({"zone_id": zid, "species": sp, **bg_sp})
            # Random month/day spatio-temporal background
            rm = int(rng.integers(1, 13))
            rd = int(rng.integers(1, 28))
            rdt = f"2024-{rm:02d}-{rd:02d}"
            bg_st = _eval_point(eng, zid, rlon, rlat, sp, rdt)
            bg_st_rows.append({"zone_id": zid, "species": sp, **bg_st})

    def _summarize(pos_list, bg_list, score_key="final"):
        y_true = np.array([1] * len(pos_list) + [0] * len(bg_list), dtype=int)
        y_score = np.array([x[score_key] for x in pos_list] + [x[score_key] for x in bg_list], dtype=float)
        pos_s = y_score[: len(pos_list)]
        bg_s = y_score[len(pos_list) :]
        p70 = float(np.percentile(bg_s, 70)) if len(bg_s) else 0.0
        hit_top30 = float(np.mean(pos_s >= p70)) if len(pos_s) else 0.0
        return {
            "n_pos": len(pos_list),
            "n_bg": len(bg_list),
            "roc_auc": round(_roc_auc(y_true, y_score), 4),
            "pr_auc": round(_pr_auc(y_true, y_score), 4),
            "pos_mean_pct": round(float(np.mean(pos_s)), 1) if len(pos_s) else 0.0,
            "bg_mean_pct": round(float(np.mean(bg_s)), 1) if len(bg_s) else 0.0,
            "lift_pct_pts": round(float(np.mean(pos_s) - np.mean(bg_s)), 1) if len(pos_s) else 0.0,
            "hit_rate_in_top30_bg": round(hit_top30 * 100.0, 1),
        }

    report = {
        "dataset": str(RAW_PATH.relative_to(DATA_DIR.parent)),
        "zones_evaluated": list(TARGET_ZONES),
        "n_occurrences_in_zones": len(pos_rows),
        "overall_spatiotemporal_final": _summarize(pos_rows, bg_st_rows, "final"),
        "overall_spatial_habitat_only": _summarize(pos_rows, bg_sp_rows, "static"),
        "overall_temporal_phenology_only": _summarize(pos_rows, bg_st_rows, "dynamic"),
        "by_zone_spatiotemporal": {},
        "by_species_spatiotemporal": {},
    }

    for zid in TARGET_ZONES:
        p_z = [r for r in pos_rows if r["zone_id"] == zid]
        b_z = [r for r in bg_st_rows if r["zone_id"] == zid]
        if p_z:
            report["by_zone_spatiotemporal"][zid] = _summarize(p_z, b_z, "final")

    for sp in ("edulis", "pinophilus", "aereus", "reticulatus"):
        p_s = [r for r in pos_rows if r["species"] == sp]
        b_s = [r for r in bg_st_rows if r["species"] == sp]
        if p_s:
            report["by_species_spatiotemporal"][sp] = _summarize(p_s, b_s, "final")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

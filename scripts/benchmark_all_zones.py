#!/usr/bin/env python3
"""Unified 8-comarca benchmark (4 Madrid + 4 Castilla y León) on real GBIF occurrences.

Evaluates all 8 active Boletaria comarcas under the exact same protocol:
- MultiZoneEngine with climatology (use_live_weather=False)
- 5x matched spatio-temporal pseudo-absences (S = H x F) and 5x same-date spatial pseudo-absences (H)
- Reports ROC-AUC (spatiotemporal S, spatial H, temporal F), PR-AUC, Lift (pts), and Top-30% Hit-Rate
  per comarca, per region (Madrid calibrated vs. CyL zero-shot), and per species.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from boletus_madrid.config import DATA_DIR
from boletus_madrid.model.engine import MultiZoneEngine

MADRID_RAW = DATA_DIR / "validation" / "gbif_boletus_madrid.json"
CYL_RAW = DATA_DIR / "raw" / "ml_cyl_boletus_occurrences.json"
OUT_PATH = DATA_DIR / "validation" / "all_8_zones_benchmark.json"

ALL_ZONES = (
    ("guadarrama_lozoya", "Valle del Lozoya", "Madrid", "Madrid (calibrado)"),
    ("alto_guadarrama", "Alto Guadarrama", "Madrid", "Madrid (calibrado)"),
    ("sierra_rincon", "Sierra del Rincón", "Madrid", "Madrid (calibrado)"),
    ("sierra_oeste", "Sierra Oeste", "Madrid", "Madrid (calibrado)"),
    ("soria_pinar_grande", "Pinar Grande", "Soria", "CyL (zero-shot)"),
    ("soria_urbion", "Pinares de Urbión", "Soria", "CyL (zero-shot)"),
    ("segovia_montes", "Montes de Segovia", "Segovia", "CyL (zero-shot)"),
    ("avila_gredos", "Gredos – El Tiemblo", "Ávila", "CyL (zero-shot)"),
)

SP_MAP = {
    "boletus edulis": "edulis",
    "edulis": "edulis",
    "boletus pinophilus": "pinophilus",
    "pinophilus": "pinophilus",
    "boletus aereus": "aereus",
    "aereus": "aereus",
    "boletus reticulatus": "reticulatus",
    "reticulatus": "reticulatus",
    "boletus aestivalis": "reticulatus",
}


def _roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    pos = y_score[y_true == 1]
    neg = y_score[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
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
    }


def _load_occurrences() -> list[dict]:
    seen = set()
    rows = []
    for src_path in (MADRID_RAW, CYL_RAW):
        if not src_path.exists():
            continue
        raw = json.loads(src_path.read_text(encoding="utf-8"))
        for r in raw:
            sp_raw = str(r.get("species") or "").strip().lower()
            sp = SP_MAP.get(sp_raw)
            if not sp:
                continue
            lat = r.get("lat")
            lon = r.get("lon")
            if lat is None or lon is None:
                continue
            lat_f, lon_f = float(lat), float(lon)
            dt_raw = str(r.get("eventDate") or r.get("event_date") or "").strip()
            if len(dt_raw) >= 10:
                dt = dt_raw[:10]
            else:
                m = int(r.get("month") or 10)
                dt = f"2024-{m:02d}-15"
            # Deduplicate by (species, rounded coords ~10m, date)
            key = (sp, round(lat_f, 4), round(lon_f, 4), dt)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"species": sp, "lat": lat_f, "lon": lon_f, "date": dt})
    return rows


def _summarize(pos_list, bg_list, score_key="final") -> dict:
    if not pos_list or not bg_list:
        return {"n_pos": len(pos_list), "n_bg": len(bg_list), "roc_auc": 0.0, "pr_auc": 0.0, "pos_mean_pct": 0.0, "bg_mean_pct": 0.0, "lift_pct_pts": 0.0, "hit_rate_in_top30_bg": 0.0}
    y_true = np.array([1] * len(pos_list) + [0] * len(bg_list), dtype=int)
    y_score = np.array([x[score_key] for x in pos_list] + [x[score_key] for x in bg_list], dtype=float)
    pos_s = y_score[: len(pos_list)]
    bg_s = y_score[len(pos_list) :]
    p70 = float(np.percentile(bg_s, 70))
    hit_top30 = float(np.mean(pos_s >= p70))
    return {
        "n_pos": len(pos_list),
        "n_bg": len(bg_list),
        "roc_auc": round(_roc_auc(y_true, y_score), 4),
        "pr_auc": round(_pr_auc(y_true, y_score), 4),
        "pos_mean_pct": round(float(np.mean(pos_s)), 1),
        "bg_mean_pct": round(float(np.mean(bg_s)), 1),
        "lift_pct_pts": round(float(np.mean(pos_s) - np.mean(bg_s)), 1),
        "hit_rate_in_top30_bg": round(hit_top30 * 100.0, 1),
    }


def main() -> None:
    eng = MultiZoneEngine()
    all_occ = _load_occurrences()
    zone_ids = [z[0] for z in ALL_ZONES]
    zone_meta = {z[0]: {"label": z[1], "province": z[2], "regime": z[3]} for z in ALL_ZONES}

    in_zone = []
    for r in all_occ:
        for zid in zone_ids:
            b = eng.zones_cfg[zid].bbox_wgs84
            if b.min_lon <= r["lon"] <= b.max_lon and b.min_lat <= r["lat"] <= b.max_lat:
                rc = dict(r)
                rc["zone_id"] = zid
                rc["region"] = "madrid" if zone_meta[zid]["province"] == "Madrid" else "cyl"
                in_zone.append(rc)
                break

    rng = np.random.default_rng(42)
    pos_rows, bg_st_rows, bg_sp_rows = [], [], []
    for r in in_zone:
        zid, sp, dt = r["zone_id"], r["species"], r["date"]
        sc = _eval_point(eng, zid, r["lon"], r["lat"], sp, dt)
        pos_rows.append({**r, **sc})
        b = eng.zones_cfg[zid].bbox_wgs84
        for _ in range(5):
            rlon = float(rng.uniform(b.min_lon, b.max_lon))
            rlat = float(rng.uniform(b.min_lat, b.max_lat))
            bg_sp = _eval_point(eng, zid, rlon, rlat, sp, dt)
            bg_sp_rows.append({"zone_id": zid, "region": r["region"], "species": sp, **bg_sp})
            rm = int(rng.integers(1, 13))
            rd = int(rng.integers(1, 28))
            rdt = f"2024-{rm:02d}-{rd:02d}"
            bg_st = _eval_point(eng, zid, rlon, rlat, sp, rdt)
            bg_st_rows.append({"zone_id": zid, "region": r["region"], "species": sp, **bg_st})

    by_zone = {}
    for zid, label, prov, regime in ALL_ZONES:
        pz = [x for x in pos_rows if x["zone_id"] == zid]
        bz_st = [x for x in bg_st_rows if x["zone_id"] == zid]
        bz_sp = [x for x in bg_sp_rows if x["zone_id"] == zid]
        by_zone[zid] = {
            "label": label,
            "province": prov,
            "regime": regime,
            "spatiotemporal": _summarize(pz, bz_st, "final"),
            "spatial": _summarize(pz, bz_sp, "static"),
            "temporal": _summarize(pz, bz_st, "dynamic"),
        }

    by_region = {}
    for reg in ("madrid", "cyl"):
        pr = [x for x in pos_rows if x["region"] == reg]
        br_st = [x for x in bg_st_rows if x["region"] == reg]
        br_sp = [x for x in bg_sp_rows if x["region"] == reg]
        by_region[reg] = {
            "spatiotemporal": _summarize(pr, br_st, "final"),
            "spatial": _summarize(pr, br_sp, "static"),
            "temporal": _summarize(pr, br_st, "dynamic"),
        }

    by_species = {}
    for sp in ("edulis", "pinophilus", "aereus", "reticulatus"):
        ps = [x for x in pos_rows if x["species"] == sp]
        bs_st = [x for x in bg_st_rows if x["species"] == sp]
        bs_sp = [x for x in bg_sp_rows if x["species"] == sp]
        by_species[sp] = {
            "spatiotemporal": _summarize(ps, bs_st, "final"),
            "spatial": _summarize(ps, bs_sp, "static"),
        }

    out = {
        "n_total_occurrences": len(pos_rows),
        "overall": {
            "spatiotemporal": _summarize(pos_rows, bg_st_rows, "final"),
            "spatial": _summarize(pos_rows, bg_sp_rows, "static"),
            "temporal": _summarize(pos_rows, bg_st_rows, "dynamic"),
        },
        "by_region": by_region,
        "by_zone": by_zone,
        "by_species": by_species,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved 8-zone benchmark to {OUT_PATH} (total n={len(pos_rows)})")
    print(f"OVERALL: S AUC={out['overall']['spatiotemporal']['roc_auc']:.3f}, H AUC={out['overall']['spatial']['roc_auc']:.3f}, F AUC={out['overall']['temporal']['roc_auc']:.3f}, PR-AUC={out['overall']['spatiotemporal']['pr_auc']:.3f}")
    for reg in ("madrid", "cyl"):
        s = by_region[reg]["spatiotemporal"]
        h = by_region[reg]["spatial"]
        print(f"  REGION {reg:6s} (n={s['n_pos']:3d}): S AUC={s['roc_auc']:.3f} | H AUC={h['roc_auc']:.3f} | PR={s['pr_auc']:.3f} | Lift=+{s['lift_pct_pts']:.1f} | Top30={s['hit_rate_in_top30_bg']:.1f}%")
    for zid, zinfo in by_zone.items():
        s = zinfo["spatiotemporal"]
        h = zinfo["spatial"]
        print(f"  ZONE {zinfo['label']:20s} ({zinfo['province']:7s}, n={s['n_pos']:2d}): S AUC={s['roc_auc']:.3f} | H AUC={h['roc_auc']:.3f} | PR={s['pr_auc']:.3f} | Lift=+{s['lift_pct_pts']:.1f} | Top30={s['hit_rate_in_top30_bg']:.1f}%")


if __name__ == "__main__":
    main()

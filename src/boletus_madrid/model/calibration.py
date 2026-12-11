"""Historical presence-background validation and ROC-AUC calibration diagnostics."""

from collections import Counter
from typing import Any, Dict, List
import numpy as np
from scipy.stats import rankdata

from .engine import MultiZoneEngine


def compute_roc_auc(presence_scores: np.ndarray, background_scores: np.ndarray) -> float:
    """Compute exact ROC-AUC via Mann-Whitney U rank statistic (1.0 = perfect separation, 0.5 = random)."""
    pos = np.asarray(presence_scores, dtype=np.float64)
    neg = np.asarray(background_scores, dtype=np.float64)
    n_pos = len(pos)
    n_neg = len(neg)
    if n_pos == 0 or n_neg == 0:
        return float("nan")

    combined = np.concatenate([pos, neg])
    ranks = rankdata(combined)
    pos_rank_sum = float(np.sum(ranks[:n_pos]))
    u_stat = pos_rank_sum - n_pos * (n_pos + 1) / 2.0
    return float(u_stat / (n_pos * n_neg))


def evaluate_occurrences(
    engine: MultiZoneEngine,
    occurrences: List[Dict[str, Any]],
    species: str = "edulis",
    scenario: str = "autumn_bloom",
    use_live_weather: bool = False,
    n_background_per_presence: int = 8,
    seed: int = 42,
) -> Dict[str, Any]:
    """Evaluate model discrimination on historical presence records vs. in-zone background points."""
    rng = np.random.default_rng(seed)
    pres_scores: List[float] = []
    bg_scores: List[float] = []
    limiting_fn: Counter = Counter()
    evaluated_count = 0
    out_of_bounds = 0

    for rec in occurrences:
        lon = rec.get("lon")
        lat = rec.get("lat")
        if lon is None or lat is None:
            continue
        raw_date = str(rec.get("eventDate") or "2026-10-18")[:10]
        if len(raw_date) != 10:
            raw_date = "2026-10-18"

        insp = engine.inspect_point(
            lon=float(lon),
            lat=float(lat),
            species=species,
            target_date=raw_date,
            scenario=scenario,
            use_live_weather=use_live_weather,
        )
        if not insp.get("in_bounds"):
            out_of_bounds += 1
            continue

        evaluated_count += 1
        score = float(insp["scores"]["final_suitability_pct"]) / 100.0
        pres_scores.append(score)
        if score < 0.35:
            limiting_fn[insp["scores"]["limiting_factor"]] += 1

        # Sample background pseudo-absences from the same zone
        zid = insp.get("zone_id", engine.default_zone_id)
        z_eng = engine.engines[zid]
        b = z_eng.cfg.bbox_wgs84
        res = z_eng.evaluate(species, raw_date, scenario, use_live_weather)
        suit_grid = res["final_suitability"]
        rr = rng.integers(0, suit_grid.shape[0], size=n_background_per_presence)
        cc = rng.integers(0, suit_grid.shape[1], size=n_background_per_presence)
        bg_scores.extend(suit_grid[rr, cc].astype(float).tolist())

    auc = compute_roc_auc(np.array(pres_scores), np.array(bg_scores)) if pres_scores else float("nan")
    mean_p = float(np.mean(pres_scores)) if pres_scores else 0.0
    mean_b = float(np.mean(bg_scores)) if bg_scores else 0.0

    return {
        "species": species,
        "evaluated_presences": evaluated_count,
        "out_of_bounds_skipped": out_of_bounds,
        "background_samples": len(bg_scores),
        "mean_presence_suitability_pct": round(mean_p * 100.0, 1),
        "mean_background_suitability_pct": round(mean_b * 100.0, 1),
        "lift_ratio": round(mean_p / max(mean_b, 1e-4), 2),
        "roc_auc": round(auc, 3) if not np.isnan(auc) else None,
        "false_negative_limiting_factors": dict(limiting_fn.most_common(5)),
    }

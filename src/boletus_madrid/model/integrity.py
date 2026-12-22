"""Human foraging crowding estimation and probabilistic data-corruption detection."""

import math
from typing import Dict, List, Optional, Tuple
import numpy as np

from ..geo.crs import wgs84_to_utm30n

# Real primary trailhead parking nodes (WGS84 lon, lat) across the modeled mountain zones.
TRAILHEAD_PARKINGS: List[Tuple[str, float, float]] = [
    ("Puerto de la Morcuera", -3.831, 40.829),
    ("Puerto de Canencia", -3.767, 40.869),
    ("Rascafría / Las Presillas", -3.880, 40.904),
    ("Puerto de Cotos", -3.961, 40.825),
    ("Puerto de Navacerrada", -4.004, 40.789),
    ("Las Dehesas (Cercedilla)", -4.063, 40.764),
    ("Montejo de la Sierra", -3.530, 41.059),
    ("Puebla de la Sierra", -3.445, 41.013),
    ("Cenicientos", -4.467, 40.264),
    ("Rozas de Puerto Real", -4.491, 40.310),
]

CALENDAR_MULTIPLIERS: Dict[str, float] = {
    "weekday": 1.0,
    "weekend": 2.1,
    "holiday": 2.6,
}

# Calibrated logistic classifier weights for P(data_corruption | z).
# Positive weights increase probability of corrupted/false observation.
CORRUPTION_BIAS: float = -4.95
CORRUPTION_WEIGHTS: Dict[str, float] = {
    "ecological_mismatch": 2.95,
    "climatic_impossibility": 2.35,
    "exif_inconsistency": 2.55,
    "cv_species_mismatch": 2.40,
    "unverified_user_risk": 1.65,
    "consensus_divergence": 2.65,
    "spam_burst_score": 2.95,
}


def tobler_hiking_speed_kmh(slope_deg: float) -> float:
    """Tobler (1993) hiking velocity v(s) = 6 * exp(-3.5 * |tan(s) + 0.05|) in km/h."""
    tan_s = math.tan(math.radians(abs(float(slope_deg))))
    return float(6.0 * math.exp(-3.5 * abs(tan_s + 0.05)))


def walking_time_from_nearest_parking(
    lon: float,
    lat: float,
    slope_deg: float = 8.0,
    tortuosity: float = 1.25,
    parkings: Optional[List[Tuple[str, float, float]]] = None,
) -> Tuple[str, float, float]:
    """Return (nearest_parking_name, straight_distance_km, tobler_walk_minutes)."""
    px, py = wgs84_to_utm30n(lon, lat)
    nodes = parkings or TRAILHEAD_PARKINGS
    best_name = ""
    best_dist_m = float("inf")
    for name, p_lon, p_lat in nodes:
        nx, ny = wgs84_to_utm30n(p_lon, p_lat)
        d_m = math.hypot(float(px) - float(nx), float(py) - float(ny))
        if d_m < best_dist_m:
            best_dist_m = d_m
            best_name = name

    dist_km = best_dist_m / 1000.0
    path_km = dist_km * tortuosity
    speed_kmh = max(tobler_hiking_speed_kmh(slope_deg), 0.5)
    walk_min = (path_km / speed_kmh) * 60.0
    return best_name, dist_km, walk_min


def estimate_human_crowding(
    walk_time_min: float,
    day_type: str = "weekday",
    dgt_traffic_load: float = 0.0,
    validator_parking_occupancy: float = 0.0,
    bio_suitability: float = 1.0,
    tau_walk_min: float = 45.0,
    kappa: float = 0.85,
) -> Dict[str, float]:
    """Superseded by model/crowding.py, which is measured; kept only for the scripts of old documents.

    Estimate normalized human foraging pressure A_hum in [0, 1] and harvest survival.

    Grounded in spatial accessibility decay (Tobler 1993; de Frutos et al. 2019; Wood et al. 2013):
      A_hum = clip((access_decay * cal_mult / 2.6) * 0.65 + 0.18 * dgt + 0.17 * val_occ, 0, 1)
      P(no recolectado | A_hum) = exp(-kappa * A_hum)
    """
    access_decay = math.exp(-max(float(walk_time_min), 0.0) / max(tau_walk_min, 1.0))
    cal_mult = CALENDAR_MULTIPLIERS.get(day_type, 1.0)
    cal_norm = (access_decay * cal_mult) / CALENDAR_MULTIPLIERS["holiday"]
    dgt = float(np.clip(dgt_traffic_load, 0.0, 1.0))
    val_occ = float(np.clip(validator_parking_occupancy, 0.0, 1.0))

    crowding = float(np.clip(0.65 * cal_norm + 0.18 * dgt + 0.17 * val_occ, 0.0, 1.0))
    unharvested_prob = float(math.exp(-kappa * crowding))
    effective_suitability = float(np.clip(float(bio_suitability) * unharvested_prob, 0.0, 1.0))
    return {
        "crowding_index": round(crowding, 4),
        "unharvested_prob": round(unharvested_prob, 4),
        "effective_suitability": round(effective_suitability, 4),
        "access_decay": round(access_decay, 4),
        "calendar_multiplier": cal_mult,
    }


def score_data_corruption_probability(
    static_habitat: float,
    dynamic_fruiting: float,
    exif_inconsistency: float = 0.5,
    cv_species_prob: Optional[float] = None,
    user_trust: float = 0.55,
    consensus_divergence: float = 0.1,
    spam_burst_score: float = 0.0,
) -> Dict[str, object]:
    """Probabilistic logistic classifier estimating P(false/corrupted pin) in [0, 100]%.

    Operating bands:
      - P < 15%:  confiable  (eligible for weighted Bayesian / public validator pool)
      - 15-45%:   revision   (down-weighted / queued for official validator review)
      - P > 45%:  cuarentena (excluded cleanly from public calibration, weight = 0.0)
    """
    h = float(np.clip(static_habitat, 0.0, 1.0))
    f = float(np.clip(dynamic_fruiting, 0.0, 1.0))
    exif_risk = float(np.clip(exif_inconsistency, 0.0, 1.0))
    cv_risk = 0.35 if cv_species_prob is None else float(np.clip(1.0 - float(cv_species_prob), 0.0, 1.0))
    trust_risk = float(np.clip(1.0 - float(user_trust), 0.0, 1.0))
    cons_div = float(np.clip(consensus_divergence, 0.0, 1.0))
    spam = float(np.clip(spam_burst_score, 0.0, 1.0))

    features = {
        "ecological_mismatch": 1.0 - h,
        "climatic_impossibility": 1.0 - f,
        "exif_inconsistency": exif_risk,
        "cv_species_mismatch": cv_risk,
        "unverified_user_risk": trust_risk,
        "consensus_divergence": cons_div,
        "spam_burst_score": spam,
    }

    logit = CORRUPTION_BIAS
    contributions: Dict[str, float] = {}
    for k, val in features.items():
        c = CORRUPTION_WEIGHTS[k] * val
        contributions[k] = round(c, 3)
        logit += c

    prob = 1.0 / (1.0 + math.exp(-max(min(logit, 30.0), -30.0)))
    prob_pct = round(prob * 100.0, 1)

    if prob_pct < 15.0:
        decision = "confiable"
        cal_weight = round(1.0 - prob, 3)
    elif prob_pct <= 45.0:
        decision = "revision"
        cal_weight = round(max(0.0, 0.45 * (1.0 - (prob_pct - 15.0) / 30.0)), 3)
    else:
        decision = "cuarentena"
        cal_weight = 0.0

    top_risk = max(contributions, key=lambda k: contributions[k])
    return {
        "corruption_prob_pct": prob_pct,
        "corruption_prob": round(prob, 4),
        "decision": decision,
        "calibration_weight": cal_weight,
        "top_risk_factor": top_risk,
        "features": {k: round(v, 3) for k, v in features.items()},
        "logit_contributions": contributions,
    }

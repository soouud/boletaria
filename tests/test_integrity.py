"""Unit tests for human foraging crowding model and data-corruption classifier."""

from boletus_madrid.model.integrity import (
    estimate_human_crowding,
    score_data_corruption_probability,
    tobler_hiking_speed_kmh,
    walking_time_from_nearest_parking,
)


def test_tobler_crowding_and_accessibility_decay():
    assert tobler_hiking_speed_kmh(0.0) > tobler_hiking_speed_kmh(25.0)
    _, dist_km, walk_min = walking_time_from_nearest_parking(-3.831, 40.829, slope_deg=5.0)
    assert dist_km < 0.2
    assert walk_min < 5.0

    near_wknd = estimate_human_crowding(10.0, day_type="weekend", dgt_traffic_load=0.7, bio_suitability=0.80)
    far_wkdy = estimate_human_crowding(90.0, day_type="weekday", dgt_traffic_load=0.1, bio_suitability=0.80)
    assert near_wknd["crowding_index"] > far_wkdy["crowding_index"]
    assert near_wknd["unharvested_prob"] < far_wkdy["unharvested_prob"]
    assert near_wknd["effective_suitability"] < far_wkdy["effective_suitability"]


def test_data_corruption_classifier_separates_legit_vs_traps():
    legit = score_data_corruption_probability(
        static_habitat=0.84,
        dynamic_fruiting=0.78,
        exif_inconsistency=0.0,
        cv_species_prob=0.94,
        user_trust=0.95,
        consensus_divergence=0.05,
        spam_burst_score=0.0,
    )
    trap = score_data_corruption_probability(
        static_habitat=0.02,
        dynamic_fruiting=0.10,
        exif_inconsistency=1.0,
        cv_species_prob=0.18,
        user_trust=0.12,
        consensus_divergence=0.90,
        spam_burst_score=0.70,
    )
    assert legit["corruption_prob_pct"] < 15.0
    assert legit["decision"] == "confiable"
    assert legit["calibration_weight"] > 0.85

    assert trap["corruption_prob_pct"] > 45.0
    assert trap["decision"] == "cuarentena"
    assert trap["calibration_weight"] == 0.0

import numpy as np
from boletus_madrid.config import load_pilot_config, load_species_profiles
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.aemet import fuse_aemet_with_open_meteo, parse_aemet_float
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import build_scenario_series


def test_aemet_parsing_and_open_meteo_fusion():
    assert parse_aemet_float("12,4") == 12.4
    assert parse_aemet_float("Ip") == 0.05
    assert parse_aemet_float("Acum", default=None) is None

    base = build_scenario_series("dry_windy", "2026-10-18")
    # Inject real AEMET mountain station rainfall on two recent dates
    d1, d2 = base.dates[-5], base.dates[-1]
    aemet_daily = {
        d1: {"precip_mm": 34.5, "temp_2m_c": 11.0, "wind_kmh": 7.2},
        d2: {"precip_mm": 6.2, "temp_2m_c": 12.5, "wind_kmh": 5.0},
    }
    fused = fuse_aemet_with_open_meteo(base, aemet_daily, station_elev_m=1159.0)
    assert fused.source.startswith("aemet+")
    assert fused.ref_elevation_m == 1159.0
    assert fused.precip_mm[-5] == 34.5
    assert fused.precip_mm[-1] == 6.2
    assert fused.wind_kmh[-1] == 5.0


def test_downscale_and_species_sensitivity():
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0  # fast test grid
    _, static = build_pilot_static_layers(cfg)
    profiles = load_species_profiles()

    bloom = build_scenario_series("autumn_bloom", "2026-10-18")
    dry = build_scenario_series("dry_windy", "2026-10-18")

    micro_bloom = downscale_microclimate(static, bloom, solar_key="solar_mid_autumn")
    micro_dry = downscale_microclimate(static, dry, solar_key="solar_mid_autumn")

    # Soil moisture and API must be substantially higher in autumn_bloom than dry_windy
    assert float(np.mean(micro_bloom["soil_moisture"])) > float(np.mean(micro_dry["soil_moisture"]))
    assert float(np.mean(micro_bloom["api_mm"])) > float(np.mean(micro_dry["api_mm"])) * 3.0

    # Higher altitude pixels must be cooler than valley floor pixels
    low_mask = static["dem"] < 1180
    high_mask = static["dem"] > 1850
    assert float(np.mean(micro_bloom["soil_temp_c"][low_mask])) > float(np.mean(micro_bloom["soil_temp_c"][high_mask])) + 3.0

    # Suitability in autumn_bloom must strictly beat dry_windy for Boletus edulis
    st_edulis = compute_static_habitat(static, profiles["edulis"], "solar_mid_autumn")
    dyn_bloom = compute_dynamic_fruiting(st_edulis["static_habitat"], micro_bloom, profiles["edulis"])
    dyn_dry = compute_dynamic_fruiting(st_edulis["static_habitat"], micro_dry, profiles["edulis"])

    assert float(np.max(dyn_bloom["final_suitability"])) > 0.55
    assert float(np.mean(dyn_bloom["final_suitability"])) > float(np.mean(dyn_dry["final_suitability"])) * 2.0

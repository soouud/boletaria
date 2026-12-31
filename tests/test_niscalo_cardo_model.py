"""Unit & regression tests for multi-guild engine, Níscalo (Lactarius) and Seta de Cardo (Pleurotus eryngii)."""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pytest

from boletus_madrid.config import load_species_profiles
from boletus_madrid.model.engine import (
    MultiZoneEngine,
    _doy_to_solar_key,
    _get_species_soil_ramps,
    _thermal_cliff_uncertainty,
)
from boletus_madrid.model.suitability import (
    compute_dynamic_fruiting,
    compute_season_gate,
    compute_static_habitat,
)
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries


def _make_static_grid(
    shape=(6, 6),
    *,
    host_id: int = 1,
    tree_species: int = 21,
    elev_m: float = 1200.0,
    slope_deg: float = 8.0,
    fcc_pct: float = 55.0,
    soil_ph: float = 6.2,
    twi: float = 7.5,
    northness: float = 0.2,
    open_habitat_id: Optional[int] = None,
    fire_year: int = 0,
) -> Dict[str, np.ndarray]:
    st: Dict[str, np.ndarray] = {
        "dem": np.full(shape, elev_m, dtype=np.float32),
        "slope_deg": np.full(shape, slope_deg, dtype=np.float32),
        "slope_rad": np.full(shape, np.deg2rad(slope_deg), dtype=np.float32),
        "aspect_deg": np.full(shape, 180.0 if northness < 0 else 0.0, dtype=np.float32),
        "aspect_rad": np.full(shape, np.pi if northness < 0 else 0.0, dtype=np.float32),
        "northness": np.full(shape, northness, dtype=np.float32),
        "eastness": np.zeros(shape, dtype=np.float32),
        "twi": np.full(shape, twi, dtype=np.float32),
        "host_id": np.full(shape, host_id, dtype=np.float32),
        "tree_species": np.full(shape, tree_species, dtype=np.float32),
        "fcc_pct": np.full(shape, fcc_pct, dtype=np.float32),
        "soil_ph": np.full(shape, soil_ph, dtype=np.float32),
        "soil_sand_pct": np.full(shape, 52.0, dtype=np.float32),
        "wind_exposure": np.full(shape, 0.35, dtype=np.float32),
        "solar_spring_late": np.full(shape, 5.4, dtype=np.float32),
        "solar_early_autumn": np.full(shape, 4.2, dtype=np.float32),
        "solar_mid_autumn": np.full(shape, 3.3, dtype=np.float32),
        "solar_late_autumn": np.full(shape, 2.2, dtype=np.float32),
        "fire_year": np.full(shape, fire_year, dtype=np.float32),
        "fire_dnbr": np.zeros(shape, dtype=np.float32),
    }
    if open_habitat_id is not None:
        st["open_habitat_id"] = np.full(shape, open_habitat_id, dtype=np.float32)
    return st


def _make_weather(
    n_days: int = 30,
    *,
    soil_temp_c: float = 12.0,
    temp_2m_c: float = 13.0,
    soil_moisture: float = 0.27,
    precip_day_offset: int = 16,
    precip_pulse_mm: float = 38.0,
    base_rain_mm: float = 1.5,
    wind_kmh: float = 10.0,
    ref_elev_m: float = 1200.0,
) -> DailyWeatherSeries:
    precip = np.full(n_days, base_rain_mm, dtype=np.float64)
    if 0 <= precip_day_offset < n_days:
        precip[n_days - 1 - precip_day_offset] += precip_pulse_mm
    temp = np.full(n_days, temp_2m_c, dtype=np.float64)
    # Give a clear thermal shock near the pulse window
    if precip_day_offset + 2 < n_days:
        temp[n_days - 1 - (precip_day_offset + 2)] = temp_2m_c + 6.0
        temp[n_days - 1 - precip_day_offset] = temp_2m_c - 3.0
    return DailyWeatherSeries(
        dates=[f"2026-10-{i + 1:02d}" for i in range(n_days)],
        precip_mm=precip,
        temp_2m_c=temp,
        soil_temp_c=np.full(n_days, soil_temp_c, dtype=np.float64),
        soil_moisture=np.full(n_days, soil_moisture, dtype=np.float64),
        wind_kmh=np.full(n_days, wind_kmh, dtype=np.float64),
        et0_mm=np.full(n_days, 1.8, dtype=np.float64),
        ref_elevation_m=ref_elev_m,
        source="synthetic-unit",
        temp_min_c=np.full(n_days, temp_2m_c - 4.0, dtype=np.float64),
    )


def test_species_profiles_metadata_and_six_species():
    profiles = load_species_profiles()
    for sp in ("edulis", "pinophilus", "aereus", "reticulatus", "niscalo", "cardo"):
        assert sp in profiles

    for sp in ("edulis", "pinophilus", "aereus", "reticulatus"):
        assert profiles[sp]["group"] == "boletus"
        assert profiles[sp]["guild"] == "ectomycorrhizal_mixed"
        assert profiles[sp]["validation_stage"] == "validado_gbif_aemet"
        assert len(profiles[sp]["season_windows"]) == 1
        assert "rain_pulse_lag_days" not in profiles[sp]

    assert profiles["niscalo"]["group"] == "otras_setas"
    assert profiles["niscalo"]["guild"] == "ectomycorrhizal_pine"
    assert profiles["niscalo"]["validation_stage"] == "modelo_ecologico"
    assert profiles["niscalo"]["min_cap_cm"] == 4
    assert "rastrillo" in profiles["niscalo"]["legal_note"].lower()

    assert profiles["cardo"]["group"] == "otras_setas"
    assert profiles["cardo"]["guild"] == "grassland_eryngium"
    assert profiles["cardo"]["validation_stage"] == "modelo_ecologico"
    assert profiles["cardo"]["min_cap_cm"] == 3
    assert len(profiles["cardo"]["season_windows"]) == 2


def test_season_gate_unimodal_and_bimodal():
    # Omitted windows / doy -> neutral 1.0
    assert compute_season_gate(290, None) == 1.0
    assert compute_season_gate(None, [[250, 360]]) == 1.0

    # Niscalo unimodal autumn window [250, 360]
    assert compute_season_gate(291, [[250, 360]]) == pytest.approx(1.0)
    assert compute_season_gate(196, [[250, 360]]) == pytest.approx(0.0)  # mid-July
    assert 0.0 < compute_season_gate(243, [[250, 360]]) < 1.0  # shoulder

    # Cardo bimodal spring + autumn [[68, 152], [272, 358]]
    assert compute_season_gate(105, [[68, 152], [272, 358]]) == pytest.approx(1.0)  # Apr 15
    assert compute_season_gate(309, [[68, 152], [272, 358]]) == pytest.approx(1.0)  # Nov 5
    assert compute_season_gate(201, [[68, 152], [272, 358]]) == pytest.approx(0.0)  # Jul 20
    assert compute_season_gate(20, [[68, 152], [272, 358]]) == pytest.approx(0.0)   # Jan 20


def test_niscalo_strict_pine_calcareous_edge_boost_and_cool_tolerance():
    profiles = load_species_profiles()
    nisc = profiles["niscalo"]
    edul = profiles["edulis"]

    # 1. Strict pine-only: oak / beech / chestnut / non-forest must be strictly 0
    for non_pine_host in (0, 2, 3, 4, 5):
        st = _make_static_grid(host_id=non_pine_host, tree_species=0)
        res = compute_static_habitat(st, nisc, "solar_mid_autumn")
        assert float(np.max(res["static_habitat"])) == 0.0

    # 1b. Burned pine pixel (host_id=0 by fire mask even if tree_species still 21, OR fire_year>0) MUST be strictly 0
    st_burnt_zeroed = _make_static_grid(host_id=0, tree_species=21, fire_year=2025)
    assert float(np.max(compute_static_habitat(st_burnt_zeroed, nisc, "solar_mid_autumn")["static_habitat"])) == 0.0
    st_burnt_raw = _make_static_grid(host_id=1, tree_species=21, fire_year=2025)
    assert float(np.max(compute_static_habitat(st_burnt_raw, nisc, "solar_mid_autumn")["static_habitat"])) == 0.0

    # 2. Accepts calcareous pine (soil_ph = 7.6) where Boletus edulis is strictly 0
    st_calc = _make_static_grid(host_id=1, tree_species=25, soil_ph=7.6, fcc_pct=48.0, elev_m=1250.0)
    res_nisc_calc = compute_static_habitat(st_calc, nisc, "solar_mid_autumn")
    res_edul_calc = compute_static_habitat(st_calc, edul, "solar_mid_autumn")
    assert float(np.mean(res_nisc_calc["static_habitat"])) > 0.65
    assert float(np.max(res_edul_calc["static_habitat"])) == 0.0

    # 3. Pine-edge boost: edge pixels bordering a clearing outscore deep pine interior
    st_patch = _make_static_grid(shape=(9, 9), host_id=0, tree_species=0, fcc_pct=50.0, soil_ph=6.4)
    st_patch["host_id"][2:7, 2:7] = 1.0
    st_patch["tree_species"][2:7, 2:7] = 21.0
    res_patch = compute_static_habitat(st_patch, nisc, "solar_mid_autumn")
    edge_score = float(res_patch["static_habitat"][2, 4])
    interior_score = float(res_patch["static_habitat"][4, 4])
    assert edge_score > interior_score > 0.6

    # 4. Cool late-autumn tolerance (soil_temp = 4.0 C -> niscalo > 0, edulis == 0)
    w_cool = _make_weather(soil_temp_c=4.0, temp_2m_c=4.5, precip_day_offset=20)
    st_pine = _make_static_grid(host_id=1, tree_species=21, soil_ph=6.0, fcc_pct=50.0)
    m_nisc = downscale_microclimate(st_pine, w_cool, solar_key="solar_late_autumn", profile=nisc)
    m_edul = downscale_microclimate(st_pine, w_cool, solar_key="solar_late_autumn", profile=edul)
    d_nisc = compute_dynamic_fruiting(
        compute_static_habitat(st_pine, nisc, "solar_late_autumn")["static_habitat"],
        m_nisc,
        nisc,
        doy=315,
    )
    d_edul = compute_dynamic_fruiting(
        compute_static_habitat(st_pine, edul, "solar_late_autumn")["static_habitat"],
        m_edul,
        edul,
        doy=315,
    )
    assert float(np.mean(d_nisc["final_suitability"])) > 0.05
    assert float(np.max(d_edul["final_suitability"])) == 0.0

    # 5. Seasonality: October peak > 0, mid-July strictly 0
    w_warm = _make_weather(soil_temp_c=13.0, temp_2m_c=14.0, precip_day_offset=20)
    m_oct = downscale_microclimate(st_pine, w_warm, solar_key="solar_mid_autumn", profile=nisc)
    hab_pine = compute_static_habitat(st_pine, nisc, "solar_mid_autumn")["static_habitat"]
    d_oct = compute_dynamic_fruiting(hab_pine, m_oct, nisc, doy=291)
    d_jul = compute_dynamic_fruiting(hab_pine, m_oct, nisc, doy=196)
    assert float(np.mean(d_oct["final_suitability"])) > 0.5
    assert float(np.max(d_jul["final_suitability"])) == 0.0

    # 6. Longer rain pulse lag [14, 28]: rain 25 days ago counted for niscalo, NOT for default [8, 22]
    w_25d = _make_weather(n_days=30, precip_day_offset=25, precip_pulse_mm=45.0, base_rain_mm=0.0)
    m_nisc_25 = downscale_microclimate(st_pine, w_25d, solar_key="solar_mid_autumn", profile=nisc)
    m_edul_25 = downscale_microclimate(st_pine, w_25d, solar_key="solar_mid_autumn", profile=edul)
    assert float(np.mean(m_nisc_25["rain_pulse_10_20d_mm"])) > 35.0
    assert float(np.mean(m_edul_25["rain_pulse_10_20d_mm"])) < 1.0


def test_cardo_safe_zero_without_open_habitat_and_ecological_gates():
    profiles = load_species_profiles()
    cardo = profiles["cardo"]

    # 1. CRITICAL SAFETY: without open_habitat_id layer, cardo MUST return strictly 0 (never host_id==0!)
    st_no_layer = _make_static_grid(
        host_id=0, tree_species=0, elev_m=900.0, slope_deg=5.0, fcc_pct=5.0, soil_ph=7.2, open_habitat_id=None
    )
    res_missing = compute_static_habitat(st_no_layer, cardo, "solar_mid_autumn")
    assert float(np.max(res_missing["static_habitat"])) == 0.0

    # 2. With open_habitat_id == 1 (natural open calcareous pasture), scores strongly > 0
    st_pasture = _make_static_grid(
        host_id=0,
        tree_species=0,
        elev_m=900.0,
        slope_deg=5.0,
        fcc_pct=5.0,
        soil_ph=7.2,
        twi=6.0,
        northness=-0.4,
        open_habitat_id=1,
    )
    res_pasture = compute_static_habitat(st_pasture, cardo, "solar_mid_autumn")
    assert float(np.mean(res_pasture["static_habitat"])) > 0.75

    # 2b. Sierra granite/gneiss pasture (pH=5.20) is NOT hard-zeroed, while calcareous pasture (pH=7.4) strictly outranks it
    st_granite = _make_static_grid(
        host_id=0, tree_species=0, elev_m=900.0, slope_deg=5.0, fcc_pct=5.0, soil_ph=5.20, twi=6.0, northness=-0.4, open_habitat_id=1
    )
    st_calc = _make_static_grid(
        host_id=0, tree_species=0, elev_m=900.0, slope_deg=5.0, fcc_pct=5.0, soil_ph=7.40, twi=6.0, northness=-0.4, open_habitat_id=1
    )
    granite_score = float(np.mean(compute_static_habitat(st_granite, cardo, "solar_mid_autumn")["static_habitat"]))
    calc_score = float(np.mean(compute_static_habitat(st_calc, cardo, "solar_mid_autumn")["static_habitat"]))
    assert 0.0 < granite_score < calc_score
    st_ultra_acid = _make_static_grid(
        host_id=0, tree_species=0, elev_m=900.0, slope_deg=5.0, fcc_pct=5.0, soil_ph=4.30, twi=6.0, northness=-0.4, open_habitat_id=1
    )
    assert float(np.max(compute_static_habitat(st_ultra_acid, cardo, "solar_mid_autumn")["static_habitat"])) == 0.0

    # 3. open_habitat_id == 0 (urban/water/dense forest), dense canopy, steep slope, or wildfire -> strictly 0
    for overrides in (
        {"open_habitat_id": 0},
        {"open_habitat_id": 1, "fcc_pct": 60.0},
        {"open_habitat_id": 1, "slope_deg": 28.0},
        {"open_habitat_id": 1, "fire_year": 2024},
    ):
        kwargs: Dict[str, Any] = dict(
            host_id=0, tree_species=0, elev_m=900.0, slope_deg=5.0, fcc_pct=5.0, soil_ph=7.2, twi=6.0
        )
        kwargs.update(overrides)
        st_bad = _make_static_grid(**kwargs)
        assert float(np.max(compute_static_habitat(st_bad, cardo, "solar_mid_autumn")["static_habitat"])) == 0.0

    # 4. Bimodal seasonality: autumn above spring, summer at zero and a cold January far below
    w_mild = _make_weather(soil_temp_c=13.0, temp_2m_c=14.0, precip_day_offset=14, ref_elev_m=900.0)
    micro = downscale_microclimate(st_pasture, w_mild, solar_key="solar_spring_late", profile=cardo)
    hab = res_pasture["static_habitat"]
    d_spr = compute_dynamic_fruiting(hab, micro, cardo, doy=105)
    d_aut = compute_dynamic_fruiting(hab, micro, cardo, doy=309)
    d_sum = compute_dynamic_fruiting(hab, micro, cardo, doy=201)
    w_cold = _make_weather(soil_temp_c=4.0, temp_2m_c=2.0, precip_day_offset=14, ref_elev_m=900.0)
    d_win = compute_dynamic_fruiting(hab, downscale_microclimate(st_pasture, w_cold, profile=cardo), cardo, doy=20)
    spring, autumn = float(np.mean(d_spr["final_suitability"])), float(np.mean(d_aut["final_suitability"]))
    assert autumn > spring > 0.25
    assert float(np.max(d_sum["final_suitability"])) == 0.0
    assert float(np.max(d_win["final_suitability"])) < 0.5 * spring
    assert "season_score" in d_spr


def test_doy_to_solar_key_and_dynamic_thermal_cliff_ramps():
    # Spring solar window now covers Pleurotus eryngii spring fruiting (Mar 6..Jul 29)
    assert _doy_to_solar_key("2026-04-15")[1] == "solar_spring_late"
    assert _doy_to_solar_key("2026-03-10")[1] == "solar_spring_late"
    # Pre-existing winter/autumn boundary unchanged
    assert _doy_to_solar_key("2027-03-01")[1] == "solar_late_autumn"
    assert _doy_to_solar_key("2026-10-18")[1] == "solar_mid_autumn"

    ramps = _get_species_soil_ramps()
    assert ramps["niscalo"] == (3.0, 7.5, 15.5, 20.5)
    assert ramps["cardo"] == (4.5, 9.0, 16.5, 21.5)
    assert ramps["edulis"] == (5.0, 11.5, 19.5, 25.0)

    # Thermal cliff widens Boletus edulis around its 5.0 C soil-temp cutoff
    sp_edul_cliff, _, _ = _thermal_cliff_uncertainty(4.0, "alta", "Alta", 5.2, 0.0, "edulis", 2, primary_pct=20.0)
    sp_edul_opt, _, _ = _thermal_cliff_uncertainty(4.0, "alta", "Alta", 14.0, 5.0, "edulis", 2, primary_pct=60.0)
    assert sp_edul_cliff > sp_edul_opt

    # Fruiting-rule species (niscalo, cardo) bypass soil-temp cliff widening (smooth 20d air Gaussian)
    assert _thermal_cliff_uncertainty(4.0, "alta", "Alta", 3.2, 0.0, "niscalo", 2, primary_pct=20.0) == (4.0, "alta", "Alta")
    assert _thermal_cliff_uncertainty(4.0, "alta", "Alta", 4.7, 1.0, "cardo", 2, primary_pct=20.0) == (4.0, "alta", "Alta")

    # Frost v2.3 calibration holds sierra_oeste at 0.0 C (0 observed frosts in Oct-Dec 2026)
    from boletus_madrid.weather.open_meteo import load_orographic_calibration

    cal = load_orographic_calibration()
    assert float(cal["sierra_oeste"]["tmin_offset_c"]) == 0.0


def test_engine_six_species_boletus_zero_regression_and_inspect_point():
    eng = MultiZoneEngine().engines["guadarrama_lozoya"]

    # 1. The 4 Boletus maps stay as they are: mean, P75, P95 and maximum. Last change on purpose: `soft_limits`, 2027-01.
    #    A hash of every bit also changed with the processor and the numpy build, with an identical map.
    expected = {
        "edulis": (0.4681, 0.9150, 0.9894, 0.9988),
        "pinophilus": (0.3596, 0.7673, 0.9854, 1.0000),
        "aereus": (0.2134, 0.3967, 0.9253, 1.0000),
        "reticulatus": (0.2869, 0.4791, 0.9484, 0.9689),
    }
    for sp, want in expected.items():
        res = eng.evaluate(sp, "2026-10-18", scenario="autumn_bloom", use_live_weather=False)
        arr = res["final_suitability"].astype(np.float64)
        got = (arr.mean(), np.percentile(arr, 75), np.percentile(arr, 95), arr.max())
        assert np.allclose(got, want, atol=2e-4), f"Boletus regression detected for {sp}: {got}"
        assert float(np.min(res["season_score"])) == 1.0  # mid-October is full season for the four

    # 2. Niscalo evaluates cleanly on real zone, produces pine habitat > 0, and exposes anti-raking legal note
    res_nisc = eng.evaluate("niscalo", "2026-10-18", scenario="autumn_bloom", use_live_weather=False)
    assert float(np.max(res_nisc["final_suitability"])) > 0.70
    assert "season_score" in res_nisc
    # Non-pine pixels strictly zero for niscalo
    non_pine = np.rint(eng.static["host_id"]) != 1
    assert float(np.max(res_nisc["final_suitability"][non_pine])) == 0.0

    # Pick the best niscalo pixel and inspect_point
    br, bc = np.unravel_index(int(np.argmax(res_nisc["final_suitability"])), res_nisc["final_suitability"].shape)
    from boletus_madrid.geo.crs import utm30n_to_wgs84

    ux, uy = eng.grid.rowcol_to_xy(np.array([float(br)]), np.array([float(bc)]))
    lon_n, lat_n = utm30n_to_wgs84(ux[0], uy[0])
    pt_nisc = eng.inspect_point(float(lon_n), float(lat_n), species="niscalo", target_date="2026-10-18")
    assert "species_legal_note" in pt_nisc["legal"]
    assert "rastrillo" in pt_nisc["legal"]["species_legal_note"].lower()
    assert "Estacionalidad" in pt_nisc["scores"]["breakdown_pct"]

    # 3. Cardo evaluates cleanly (safe zero if open_habitat_id not present yet, >0 if loaded)
    res_cardo = eng.evaluate("cardo", "2026-10-18", scenario="autumn_bloom", use_live_weather=False)
    if "open_habitat_id" not in eng.static:
        assert float(np.max(res_cardo["final_suitability"])) == 0.0
    else:
        assert np.all(np.isfinite(res_cardo["final_suitability"]))

    # 4. Synthetic open_habitat_id injection verifies inspect_point & grassland findings isolation
    orig_open = eng.static.get("open_habitat_id")
    try:
        synth_open = np.zeros_like(eng.static["host_id"], dtype=np.float32)
        legal2 = np.rint(eng.static["legal_zone"]) == 2
        candidates = np.argwhere(legal2 & (eng.static["fcc_pct"] <= 20.0) & (eng.static["slope_deg"] <= 15.0))
        assert candidates.size > 0
        cr, cc = int(candidates[0, 0]), int(candidates[0, 1])
        synth_open[cr, cc] = 1.0
        eng.static["open_habitat_id"] = synth_open
        eng._static_cache.clear()
        eng._result_cache.clear()

        ux_c, uy_c = eng.grid.rowcol_to_xy(np.array([float(cr)]), np.array([float(cc)]))
        lon_c, lat_c = utm30n_to_wgs84(ux_c[0], uy_c[0])
        pt_cardo = eng.inspect_point(float(lon_c), float(lat_c), species="cardo", target_date="2026-04-15")
        assert pt_cardo["ecology"]["open_habitat_id"] == 1
        assert "Pastizal" in pt_cardo["ecology"]["host_label"]
        assert "private_pasture_notice" in pt_cardo["legal"]
        assert "species_legal_note" in pt_cardo["legal"]

        # Findings update on cardo never turns open_habitat_id == 0 pixels into pasture
        zero_hab = np.zeros_like(eng.static["host_id"], dtype=np.float32)
        ones_dyn = np.ones_like(eng.static["host_id"], dtype=np.float32)
        st_adj, _, final_adj, _ = eng._apply_findings_update(
            [{"lon": float(lon_c), "lat": float(lat_c), "date": "2026-04-14", "found": True}],
            "2026-04-15",
            zero_hab,
            ones_dyn,
            guild="grassland_eryngium",
        )
        assert float(np.max(st_adj[synth_open == 0])) == 0.0
        assert float(st_adj[cr, cc]) > 0.0
        assert float(final_adj[cr, cc]) > 0.0
    finally:
        if orig_open is None:
            eng.static.pop("open_habitat_id", None)
        else:
            eng.static["open_habitat_id"] = orig_open
        eng._static_cache.clear()
        eng._result_cache.clear()


def test_historical_bands_and_climatology_for_niscalo_and_cardo():
    eng = MultiZoneEngine().engines["guadarrama_lozoya"]
    for sp in ("niscalo", "cardo"):
        res_clim = eng.evaluate(sp, "2026-10-18", scenario="climatology_10y", use_live_weather=False)
        assert res_clim["final_suitability"].shape == eng.static["dem"].shape
        assert np.all(np.isfinite(res_clim["final_suitability"]))

        bands = eng.compute_historical_multi_year_bands(sp, 2026, 10)
        assert bands is not None
        assert "2026-10-18" in bands["by_date"]
        assert "10y" in bands["by_date"]["2026-10-18"]

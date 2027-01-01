from datetime import date, timedelta
import numpy as np

from boletus_madrid.api.server import create_app
from boletus_madrid.config import DATA_DIR, load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine, MultiZoneEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.weather.open_meteo import DailyWeatherSeries


def test_forecast_curve_matches_inspect_and_summary_across_scenarios(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    store = FindingsStore(db_path=tmp_path / "findings.db")
    store.add_finding(species="edulis", lon=-3.83, lat=40.86, target_date="2026-10-16", found=True)
    store.add_finding(species="edulis", lon=-3.81, lat=40.85, target_date="2026-10-17", found=False)

    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=store)
    app = create_app(engine=eng, findings_store=store)
    client = app.test_client()

    base_date = "2026-10-18"
    lon, lat = -3.83, 40.86

    for scenario in ("autumn_bloom", "dry_windy", "early_warm_storm", "late_frost"):
        r_fc = client.get(
            f"/api/forecast?species=edulis&date={base_date}&days=10&scenario={scenario}&live=false&lon={lon}&lat={lat}"
        )
        assert r_fc.status_code == 200
        fc_data = r_fc.get_json()
        assert len(fc_data["days"]) == 11

        for d in fc_data["days"]:
            d_iso = d["date"]
            r_insp = client.get(
                f"/api/inspect?lon={lon}&lat={lat}&species=edulis&date={d_iso}&base_date={base_date}&scenario={scenario}&live=false"
            )
            assert r_insp.status_code == 200
            insp = r_insp.get_json()
            # /api/inspect uses public_api=True (integer-rounded %) whereas /api/forecast uses 1-decimal float %
            assert abs(insp["scores"]["final_suitability_pct"] - d["point_suitability_pct"]) <= 0.55

            r_sum = client.get(
                f"/api/summary?species=edulis&date={d_iso}&base_date={base_date}&scenario={scenario}&live=false"
            )
            assert r_sum.status_code == 200
            sum_json = r_sum.get_json()
            # /api/summary also integer-rounds max_suitability_pct for public responses vs 1-decimal in /api/forecast
            assert abs(sum_json["stats"]["max_suitability_pct"] - d["max_suitability_pct"]) <= 0.55
            assert abs(sum_json["stats"]["optimal_harvestable_ha"] - d["optimal_harvestable_ha"]) <= 1.0

        r_tile = client.get(
            f"/tiles/layer/suitability/11/1002/770.png?species=edulis&date=2026-10-22&base_date={base_date}&scenario={scenario}&live=false"
        )
        assert r_tile.status_code == 200
        assert r_tile.data[:4] == b"\x89PNG"


def test_live_auto_anchor_prevents_curve_vs_inspect_divergence(tmp_path, monkeypatch):
    import boletus_madrid.model.engine as engine_mod
    import boletus_madrid.weather.store as weather_store_mod

    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    today = date.today()
    today_iso = today.isoformat()
    start = today - timedelta(days=28)
    end = today + timedelta(days=11)
    total_days = (end - start).days + 1
    dates = [(start + timedelta(days=i)).isoformat() for i in range(total_days)]

    precip = np.full(total_days, 1.5, dtype=np.float64)
    precip[14:21] = [6.0, 14.0, 22.0, 15.0, 8.0, 4.0, 2.0]
    precip[29:] = [0.0, 4.0, 16.0, 8.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0][: len(precip[29:])]
    temp_2m = 12.0 + 2.5 * np.sin(np.linspace(0, 3.5, total_days))
    soil_temp = temp_2m + 0.6
    soil_moist = np.clip(0.24 + 0.004 * precip, 0.12, 0.44)
    wind = np.full(total_days, 9.0, dtype=np.float64)
    et0 = np.full(total_days, 1.8, dtype=np.float64)

    def _fake_open_meteo(lat, lon, target_date, lookback_days=28, forecast_days=0, **kwargs):
        t_dt = date.fromisoformat(target_date[:10])
        s_dt = t_dt - timedelta(days=lookback_days)
        e_dt = t_dt + timedelta(days=forecast_days)
        keep = [i for i, d_s in enumerate(dates) if s_dt.isoformat() <= d_s <= e_dt.isoformat()]
        idx = np.asarray(keep, dtype=np.int64)
        return DailyWeatherSeries(
            dates=[dates[i] for i in keep],
            precip_mm=precip[idx].copy(),
            temp_2m_c=temp_2m[idx].copy(),
            soil_temp_c=soil_temp[idx].copy(),
            soil_moisture=soil_moist[idx].copy(),
            wind_kmh=wind[idx].copy(),
            et0_mm=et0[idx].copy(),
            ref_elevation_m=1350.0,
            source="open-meteo-mock",
        )

    class _FakeAEMETClient:
        is_configured = True

    def _fake_aemet_daily(station_id, target_date, **_options):
        # Observed rainfall only up to today
        return {
            (today - timedelta(days=1)).isoformat(): {"precip_mm": 5.0, "temp_mean_c": 11.2, "wind_kmh": 8.0},
            today_iso: {"precip_mm": 0.0, "temp_mean_c": 12.4, "wind_kmh": 7.5},
        }

    monkeypatch.setattr(weather_store_mod, "DEFAULT_WEATHER_DB", tmp_path / "weather_history.db")
    monkeypatch.setattr(engine_mod, "fetch_open_meteo_series", _fake_open_meteo)
    monkeypatch.setattr(engine_mod, "AEMETClient", _FakeAEMETClient)
    monkeypatch.setattr(engine_mod, "fetch_aemet_daily_summary", _fake_aemet_daily)

    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    lon, lat = -3.83, 40.86
    fc = eng.forecast_evolution(species="edulis", base_date=today_iso, days=10, use_live_weather=True, lon=lon, lat=lat)
    assert fc["weather_source"].startswith("aemet+")
    assert len(fc["days"]) == 11

    for d in fc["days"]:
        # Even WITHOUT explicit base_date, live queries anchor to today automatically
        insp_no_base = eng.inspect_point(lon, lat, species="edulis", target_date=d["date"], use_live_weather=True)
        assert insp_no_base["weather_source"].startswith("aemet+")
        assert abs(insp_no_base["scores"]["final_suitability_pct"] - d["point_suitability_pct"]) <= 0.1

        insp_with_base = eng.inspect_point(
            lon, lat, species="edulis", target_date=d["date"], use_live_weather=True, base_date=today_iso
        )
        assert abs(insp_with_base["scores"]["final_suitability_pct"] - d["point_suitability_pct"]) <= 0.1


def test_real_point_407509_minus404846_consistency():
    zones_dir = DATA_DIR / "zones"
    if not zones_dir.exists() or not any(zones_dir.iterdir()):
        return

    eng = MultiZoneEngine()
    lon, lat = -4.04846, 40.7509
    today_iso = date.today().isoformat()

    for scenario in ("autumn_bloom", "dry_windy"):
        fc = eng.forecast_evolution(
            species="edulis",
            base_date=today_iso,
            days=10,
            scenario=scenario,
            use_live_weather=False,
            lon=lon,
            lat=lat,
        )
        assert len(fc["days"]) == 11
        for d in fc["days"]:
            insp = eng.inspect_point(
                lon,
                lat,
                species="edulis",
                target_date=d["date"],
                scenario=scenario,
                use_live_weather=False,
                base_date=today_iso,
            )
            assert abs(insp["scores"]["final_suitability_pct"] - d["point_suitability_pct"]) <= 0.1


def test_studio_forecast_and_summary_align_with_calendar_and_exclude_prohibited(tmp_path):
    from boletus_madrid.account.store import AccountStore

    # 1. Alignment between forecast_evolution, get_summary, and /api/account/calendar (plus inspect=1)
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot_align"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    acc_path = tmp_path / "account.json"
    acc = AccountStore(acc_path)
    acc.update_profile({"plan": "pro"})
    app = create_app(engine=eng, account_path=acc_path)
    client = app.test_client()

    today = date.today()
    today_iso = today.isoformat()
    r_cal = client.get(
        f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={today.year}&month={today.month}&live=false"
    )
    assert r_cal.status_code == 200
    cal_data = r_cal.get_json()
    cal_today = next(d for d in cal_data["days"] if d["date"] == today_iso)
    assert "&inspect=1" in cal_today["studio_url"]

    fc = eng.forecast_evolution(species="edulis", base_date=today_iso, days=10, scenario="autumn_bloom", use_live_weather=False)
    assert fc["days"][0]["max_suitability_pct"] == cal_today["suitability_pct"]

    summary = eng.get_summary(species="edulis", target_date=today_iso, scenario="autumn_bloom", use_live_weather=False)
    assert summary["stats"]["max_suitability_pct"] == int(round(cal_today["suitability_pct"]))

    # 2. Prohibited pixels (legal == 0) must NEVER inflate max_suitability_pct in forecast_evolution or get_summary
    eval_res = eng.evaluate(species="edulis", target_date="2026-10-18", scenario="autumn_bloom", use_live_weather=False)
    suit = eval_res["final_suitability"]
    orig_legal = eng.static["legal_zone"].copy()
    try:
        # Mark every pixel with suitability >= 0.35 as prohibited (legal == 0)
        high_mask = suit >= 0.35
        assert np.any(high_mask)
        eng.static["legal_zone"] = np.where(high_mask, 0.0, 2.0).astype(np.float32)
        eng._forecast_cache.clear()

        fc_masked = eng.forecast_evolution(
            species="edulis", base_date="2026-10-18", days=3, scenario="autumn_bloom", use_live_weather=False
        )
        sum_masked = eng.get_summary(
            species="edulis", target_date="2026-10-18", scenario="autumn_bloom", use_live_weather=False
        )
        assert fc_masked["days"][0]["max_suitability_pct"] < 35.1
        assert sum_masked["stats"]["max_suitability_pct"] <= 35

        # When every pixel is prohibited, both return strictly 0
        eng.static["legal_zone"] = np.zeros_like(orig_legal, dtype=np.float32)
        eng._forecast_cache.clear()
        fc_zero = eng.forecast_evolution(
            species="edulis", base_date="2026-10-18", days=2, scenario="autumn_bloom", use_live_weather=False
        )
        sum_zero = eng.get_summary(
            species="edulis", target_date="2026-10-18", scenario="autumn_bloom", use_live_weather=False
        )
        assert fc_zero["days"][0]["max_suitability_pct"] == 0.0
        assert sum_zero["stats"]["max_suitability_pct"] == 0
    finally:
        eng.static["legal_zone"] = orig_legal
        eng._forecast_cache.clear()

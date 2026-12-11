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
            assert abs(insp["scores"]["final_suitability_pct"] - d["point_suitability_pct"]) <= 0.1

            r_sum = client.get(
                f"/api/summary?species=edulis&date={d_iso}&base_date={base_date}&scenario={scenario}&live=false"
            )
            assert r_sum.status_code == 200
            sum_json = r_sum.get_json()
            assert abs(sum_json["stats"]["max_suitability_pct"] - d["max_suitability_pct"]) <= 0.1
            assert abs(sum_json["stats"]["optimal_harvestable_ha"] - d["optimal_harvestable_ha"]) <= 0.2

        r_tile = client.get(
            f"/tiles/layer/suitability/11/1002/770.png?species=edulis&date=2026-10-22&base_date={base_date}&scenario={scenario}&live=false"
        )
        assert r_tile.status_code == 200
        assert r_tile.data[:4] == b"\x89PNG"


def test_live_auto_anchor_prevents_curve_vs_inspect_divergence(tmp_path, monkeypatch):
    import boletus_madrid.model.engine as engine_mod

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

    def _fake_aemet_daily(station_id, target_date):
        # Observed rainfall only up to today
        return {
            (today - timedelta(days=1)).isoformat(): {"precip_mm": 5.0, "temp_mean_c": 11.2, "wind_kmh": 8.0},
            today_iso: {"precip_mm": 0.0, "temp_mean_c": 12.4, "wind_kmh": 7.5},
        }

    def _fake_aemet_fc(ine_code):
        return {
            (today + timedelta(days=1)).isoformat(): {"precip_mm": 12.0, "temp_mean_c": 10.5, "wind_kmh": 11.0},
            (today + timedelta(days=2)).isoformat(): {"precip_mm": 18.0, "temp_mean_c": 9.8, "wind_kmh": 9.0},
        }

    monkeypatch.setattr(engine_mod, "fetch_open_meteo_series", _fake_open_meteo)
    monkeypatch.setattr(engine_mod, "AEMETClient", _FakeAEMETClient)
    monkeypatch.setattr(engine_mod, "fetch_aemet_daily_summary", _fake_aemet_daily)
    monkeypatch.setattr(engine_mod, "fetch_aemet_forecast_7d", _fake_aemet_fc)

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

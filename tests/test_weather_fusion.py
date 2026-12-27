"""Regression tests for the station/model weather fusion: partial days, altitude, soil moisture and wind."""

from datetime import date, datetime, timedelta
import os

import numpy as np
import pytest

import boletus_madrid.weather.aemet as aemet
from boletus_madrid.config import load_zones_config
from boletus_madrid.dev.platform import ZONE_AEMET_STATIONS
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, _parse_open_meteo_payload
from boletus_madrid.weather.store import WeatherHistoryStore

TODAY = date.today()
STATION_M = 1894.0


def _d(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def _series(first: int, last: int, precip: float = 1.0) -> DailyWeatherSeries:
    dates = [_d(i) for i in range(first, last + 1)]

    def full(v):
        return np.full(len(dates), float(v))

    return DailyWeatherSeries(
        dates=dates, precip_mm=full(precip), temp_2m_c=full(10), soil_temp_c=full(10), soil_moisture=full(0.2),
        wind_kmh=full(8), et0_mm=full(2), ref_elevation_m=1300.0, source="open-meteo-live", temp_min_c=full(5),
    )


def _hours(first_end: datetime, n: int, **vals):
    return [{"fint": (first_end + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%S"), **vals} for h in range(n)]


class _Client:
    is_configured = True
    hourly: list = []
    daily: list = []

    def __init__(self, *a, **k):
        pass

    def get_current_observations(self, idema):
        return self.hourly

    def get_station_daily(self, idema, start, end):
        if isinstance(self.daily, Exception):
            raise self.daily
        return self.daily


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(aemet, "AEMETClient", _Client)
    monkeypatch.setattr(_Client, "hourly", [])
    monkeypatch.setattr(_Client, "daily", [])
    return _Client


def _summary(tmp_path, lookback=28):
    return aemet.fetch_aemet_daily_summary("2462", TODAY.isoformat(), lookback_days=lookback, cache_dir=tmp_path)


def _expire(tmp_path):
    for f in tmp_path.glob("aemet*.json"):
        os.utime(f, (0, 0))


def test_partial_days_are_not_observed_days(tmp_path, client):
    yesterday = datetime.combine(TODAY - timedelta(days=1), datetime.min.time())
    # 24 h window requested at 06:00: 18 h of yesterday + 6 h of today
    client.hourly = _hours(yesterday + timedelta(hours=7), 24, prec=0.0, ta=9.0, tamin=6.0, vv=2.0)
    assert _summary(tmp_path) == {}


def test_consecutive_windows_complete_yesterday(tmp_path, client):
    yesterday = datetime.combine(TODAY - timedelta(days=1), datetime.min.time())
    client.hourly = _hours(yesterday - timedelta(hours=6), 14, prec=2.0, ta=4.0, tamin=-3.0, vv=2.0)
    _summary(tmp_path)
    _expire(tmp_path)
    client.hourly = _hours(yesterday + timedelta(hours=8), 23, prec=0.5, ta=10.0, tamin=8.0, vv=2.0)
    out = _summary(tmp_path)
    assert TODAY.isoformat() not in out
    # 7 h at 2 mm + 17 h at 0.5 mm; the night frost of the first window survives
    assert out[_d(-1)]["precip_mm"] == pytest.approx(7 * 2.0 + 17 * 0.5)
    assert out[_d(-1)]["temp_min_c"] == -3.0
    assert out[_d(-1)]["wind_kmh"] == pytest.approx(7.2)


def test_validated_climatology_wins_and_survives_an_outage(tmp_path, client):
    yesterday = datetime.combine(TODAY - timedelta(days=1), datetime.min.time())
    client.hourly = _hours(yesterday + timedelta(hours=1), 24, prec=0.0, ta=9.0)
    client.daily = [
        {"fecha": _d(-1), "prec": "22,0", "tmed": "8,0"},
        {"fecha": _d(-9), "prec": "5,0", "tmed": "7,0"},
    ]
    assert _summary(tmp_path)[_d(-1)]["precip_mm"] == 22.0
    _expire(tmp_path)
    client.daily = RuntimeError("503")
    out = _summary(tmp_path)
    assert out[_d(-1)]["precip_mm"] == 22.0 and out[_d(-9)]["precip_mm"] == 5.0


def test_store_and_reread_does_not_accumulate_lapse_or_moisture(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w.db")
    # Station: 4 mm/day more than the model, and no data for the last 5 days
    obs = {_d(i): {"precip_mm": 5.0, "temp_2m_c": 6.0, "temp_min_c": 1.0} for i in range(-28, -5)}
    first = aemet.fuse_aemet_with_open_meteo(_series(-28, 10), obs, station_elev_m=STATION_M)
    store.upsert_series("z", first)
    for _ in range(5):
        past = store.load_series("z", _d(-28), _d(-1), require_all_observed=True)
        merged = store.merge_series(past, _series(-3, 10))
        again = aemet.fuse_aemet_with_open_meteo(merged, obs, station_elev_m=STATION_M)
        store.upsert_series("z", again)
        assert again.dates == first.dates
        np.testing.assert_allclose(again.temp_2m_c, first.temp_2m_c, atol=1e-6)
        np.testing.assert_allclose(again.temp_min_c, first.temp_min_c, atol=1e-6)
        np.testing.assert_allclose(again.soil_temp_c, first.soil_temp_c, atol=1e-6)
        np.testing.assert_allclose(again.soil_moisture, first.soil_moisture, atol=1e-6)


def test_station_rain_reaches_soil_moisture_and_fades():
    base = _series(-10, 10, precip=0.0)
    i = base.dates.index(_d(-2))
    wet = aemet.fuse_aemet_with_open_meteo(base, {_d(-2): {"precip_mm": 30.0}}, station_elev_m=1300.0)
    gain = wet.soil_moisture - base.soil_moisture
    assert np.all(gain[:i] == 0)
    assert gain[i] == pytest.approx(0.105)
    assert np.all(np.diff(gain[i:]) < 0) and gain[i + 5] > 0.04
    dry = aemet.fuse_aemet_with_open_meteo(_series(-10, 10, 20.0), {_d(-2): {"precip_mm": 0.0}}, station_elev_m=1300.0)
    assert dry.soil_moisture[i] < 0.2


def test_wind_is_a_daily_mean_like_the_station():
    daily = {
        "time": [_d(-1), _d(0)], "precipitation_sum": [0, 0], "temperature_2m_mean": [10, 10],
        "et0_fao_evapotranspiration": [2, 2], "wind_speed_10m_max": [30.0, 30.0], "wind_speed_10m_mean": [15.0, None],
    }
    wind = _parse_open_meteo_payload({"daily": daily}, 1300.0, "x").wind_kmh
    assert wind[0] == 15.0
    assert 15.0 < wind[1] < 21.0  # older payloads: maximum scaled to a mean, never used as is


def test_station_and_municipality_codes():
    zones = load_zones_config()
    assert zones["sierra_rincon"].ref_station["ine_code"] == "28027"  # Buitrago del Lozoya
    assert zones["sierra_oeste"].ref_station["ine_code"] == "28125"  # Robledo de Chavela
    for zid, st in ZONE_AEMET_STATIONS.items():
        assert st["idema"] == zones[zid].ref_station["idema"], zid


def test_invented_weather_is_removed_from_the_history(tmp_path):
    """The suite used to leave «open-meteo-mock» days in the real database, marked as observed."""
    import sqlite3
    from boletus_madrid.weather.store import WeatherHistoryStore

    db = tmp_path / "w.db"
    WeatherHistoryStore(db)
    with sqlite3.connect(db) as conn:
        for day, source in (("2026-01-01", "aemet+open-meteo-mock+oro"), ("2026-01-02", "open-meteo-live+oro")):
            conn.execute("INSERT INTO daily_weather (zone_id, date, precip_mm, temp_2m_c, soil_temp_c, soil_moisture, wind_kmh, et0_mm, "
                         "ref_elevation_m, source, is_observed, updated_at) VALUES ('z', ?, 1, 1, 1, 0.2, 1, 1, 1000, ?, 1, '')", (day, source))
    WeatherHistoryStore(db)
    with sqlite3.connect(db) as conn:
        assert [r[0] for r in conn.execute("SELECT date FROM daily_weather")] == ["2026-01-02"]


def test_outage_fresher_hourly_updates_provisional_without_overwriting_validated(tmp_path, client):
    yesterday = datetime.combine(TODAY - timedelta(days=1), datetime.min.time())
    # First call: daily climatology fails, only provisional hourly (22h) exists for yesterday
    client.hourly = _hours(yesterday + timedelta(hours=1), 22, prec=1.0, ta=9.0)
    client.daily = RuntimeError("503")
    first = _summary(tmp_path)
    assert first[_d(-1)]["precip_mm"] == pytest.approx(22.0)
    # Second call: cache expires, climatology still down, but 24h hourly now has 2 more hours of rain
    _expire(tmp_path)
    client.hourly = _hours(yesterday + timedelta(hours=1), 24, prec=1.0, ta=9.0)
    second = _summary(tmp_path)
    assert second[_d(-1)]["precip_mm"] == pytest.approx(24.0)


def test_thermal_cliff_ignores_phantom_air_tmin_and_clamps_winter_dormancy():
    from boletus_madrid.model.engine import _thermal_cliff_uncertainty

    # 1) Mild soil temp (13 C) + 0 C air T_min must NOT widen suitability spread (suitability.py ignores air T_min)
    sp, lvl, _ = _thermal_cliff_uncertainty(
        base_spread_pct=4.0, conf_level="alta", conf_label="Alta",
        soil_temp_c=13.0, temp_min_c=0.0, species="edulis", day_offset=3, primary_pct=60.0,
    )
    assert sp == pytest.approx(4.0) and lvl == "alta"

    # 2) Winter dormancy day (primary_pct < 1.5) near soil cutoff must NOT emit [0%, 18%]
    sp_w, _, _ = _thermal_cliff_uncertainty(
        base_spread_pct=6.0, conf_level="media", conf_label="Media",
        soil_temp_c=5.0, temp_min_c=0.0, species="edulis", day_offset=3, primary_pct=0.0,
    )
    assert sp_w <= 2.5


def test_downscale_valley_inversion_is_zero_mean_spatial_anomaly():
    from boletus_madrid.config import load_pilot_config
    from boletus_madrid.geo.pilot_data import build_pilot_static_layers
    from boletus_madrid.weather.downscale import downscale_microclimate
    from boletus_madrid.weather.open_meteo import build_scenario_series

    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    _, static = build_pilot_static_layers(cfg)
    calm_series = build_scenario_series("autumn_bloom", "2026-10-18")
    calm_series.wind_kmh[:] = 2.0
    micro = downscale_microclimate(static, calm_series)
    vinv = micro["valley_inversion_c"]
    # Zero spatial mean prevents double-subtracting the station/zone T_min anchor
    assert abs(float(np.mean(vinv))) < 1e-4
    # Deep calm hollows still pool cold air relative to ridges
    assert float(np.min(vinv)) < -0.5 and float(np.max(vinv)) > 0.0


def test_open_meteo_cache_file_hit_blends_medium_range_ai_ensemble(tmp_path, monkeypatch):
    import json
    import boletus_madrid.weather.open_meteo as om

    lat, lon = 40.88, -3.82
    start = TODAY - timedelta(days=28)
    end = TODAY + timedelta(days=10)
    dates = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    n = len(dates)
    cache_file = tmp_path / f"openmeteo_{lat:.3f}_{lon:.3f}_{start.isoformat()}_{end.isoformat()}.json"
    cache_file.write_text(json.dumps({
        "elevation": 1200.0,
        "daily": {
            "time": dates,
            "temperature_2m_mean": [10.0] * n,
            "temperature_2m_min": [4.0] * n,
            "precipitation_sum": [1.0] * n,
            "et0_fao_evapotranspiration": [1.5] * n,
            "wind_speed_10m_mean": [8.0] * n,
        },
    }), encoding="utf-8")

    called = {"count": 0}

    def _fake_blend(series, **kwargs):
        called["count"] += 1
        return series

    monkeypatch.setattr(om, "_maybe_blend_medium_range_ai_ensemble", _fake_blend)
    om.fetch_open_meteo_series(lat, lon, TODAY.isoformat(), lookback_days=28, forecast_days=10, cache_dir=tmp_path)
    assert called["count"] == 1


def test_sqlite_has_forecast_snapshot_today_and_shadow_readback(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w.db")
    assert store.backend == "sqlite"
    today_iso = TODAY.isoformat()
    assert store.has_forecast_snapshot_today("guadarrama_lozoya", today_iso) is False
    store.upsert_series("guadarrama_lozoya", _series(-10, 5), today_iso=today_iso)
    assert store.has_forecast_snapshot_today("guadarrama_lozoya", today_iso) is True
    assert store.has_forecast_snapshot_today("guadarrama_lozoya", _d(-1)) is False
    store.upsert_shadow_predictions("m1", "guadarrama_lozoya", today_iso, {"edulis": [{"date": today_iso, "score": 0.4, "better_than_pct": 70.0}]})
    rows = store.load_shadow_predictions("guadarrama_lozoya", model_id="m1", issued_date=today_iso)
    assert len(rows) == 1 and rows[0]["species"] == "edulis" and rows[0]["better_than_pct"] == pytest.approx(70.0)


def test_fresh_today_store_fast_path_is_live_aemet_while_offline_fallback_is_cache_aemet(tmp_path, monkeypatch):
    import sqlite3
    import boletus_madrid.model.engine as engine_mod
    from boletus_madrid.config import load_pilot_config
    from boletus_madrid.geo.io import save_raster_stack
    from boletus_madrid.geo.pilot_data import build_pilot_static_layers
    from boletus_madrid.model.engine import BoletusEngine, _classify_weather_mode

    cfg = load_pilot_config()
    cfg.resolution_m = 300.0
    pilot_dir = tmp_path / "pilot"
    save_raster_stack(pilot_dir, *build_pilot_static_layers(cfg))

    store = WeatherHistoryStore(tmp_path / "weather.db")
    today_iso = TODAY.isoformat()
    fresh = _series(-28, 10)
    fresh.source = "aemet+open-meteo-live+aifs"
    store.upsert_series("guadarrama_lozoya", fresh, today_iso=today_iso)

    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    eng._weather_store = store
    # Block external network calls to prove both paths come strictly from WeatherHistoryStore
    monkeypatch.setattr(
        engine_mod, "fetch_open_meteo_series", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline"))
    )

    # 1) Fast-path 1b: today_rec.updated_at == today_iso -> classified as live_aemet (green AEMET badge)
    live_series = eng.get_weather(today_iso, use_live_weather=True, forecast_days=10)
    assert _classify_weather_mode(live_series.source) == "live_aemet"

    # 2) Genuine offline fallback: stale updated_at forces network attempt -> fails -> falls back to cache_aemet
    with sqlite3.connect(store.db_path) as conn:
        conn.execute("UPDATE daily_weather SET updated_at = '2025-01-01T00:00:00Z'")
    eng._weather_cache.clear()
    eng._weather_store._read_cache.clear()
    fallback_series = eng.get_weather(today_iso, use_live_weather=True, forecast_days=10)
    assert _classify_weather_mode(fallback_series.source) == "cache_aemet"

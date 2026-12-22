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

"""How each day of weather is stored, who measured it, and what the map does when a service does not answer."""

from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path
import sqlite3

import numpy as np
import pytest

from boletus_madrid.config import load_species_profiles, load_zones_config, use_madrid_time
from boletus_madrid.model import engine as engine_mod, shadow, when_blend
from boletus_madrid.model.engine import BoletusEngine, MultiZoneEngine
from boletus_madrid.model.suitability import compute_dynamic_fruiting
from boletus_madrid.weather import aemet, open_meteo
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
from boletus_madrid.weather.store import WeatherHistoryStore, is_settled, station_share

ROOT = Path(__file__).resolve().parents[1]
ZONE = "alto_guadarrama"
TODAY = date(2026, 11, 20)


def ago(k: int, today: date = TODAY) -> str:
    return (today - timedelta(days=k)).isoformat()


def series(first: int, last: int, rain=2.0, tmin=3.0, elev=1300.0, source="open-meteo-live", today=TODAY, temp=8.0):
    """Days from `first` days ago to `last` days ago (negative = forecast), all alike."""
    n = first - last + 1
    f = lambda v: np.full(n, float(v))  # noqa: E731
    return DailyWeatherSeries(
        dates=[ago(first - i, today) for i in range(n)], precip_mm=f(rain), temp_2m_c=f(temp), soil_temp_c=f(temp), soil_moisture=f(0.25),
        wind_kmh=f(8), et0_mm=f(1), ref_elevation_m=elev, source=source, temp_min_c=f(tmin),
    )


def measured(days, rain=10.0, tmin=-2.0, share=1.0):
    return {ago(k): {"precip_mm": rain, "temp_2m_c": 5.0, "temp_min_c": tmin, "wind_kmh": 8.0, "station_share": share} for k in days}


def fuse(base, obs, elev=1894.0):
    return aemet.fuse_aemet_with_open_meteo(base, obs, station_elev_m=elev)


@pytest.fixture
def store(tmp_path):
    return WeatherHistoryStore(tmp_path / "w.db", cache_ttl_seconds=0)


@pytest.fixture(scope="module")
def sync():
    spec = importlib.util.spec_from_file_location("sync_refinado", ROOT / "scripts" / "sync_weather_store.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------- a measured day stays measured
def test_half_an_answer_never_erases_what_the_stations_measured(store):
    store.upsert_series(ZONE, fuse(series(30, 0), measured(range(1, 31))), today_iso=TODAY.isoformat())
    # Next visit: AEMET only gives yesterday. The other days come from the weather model
    store.upsert_series(ZONE, fuse(series(28, 0), measured([1])), today_iso=TODAY.isoformat())
    rows = store.load_rows(ZONE, ago(30), ago(1))
    assert {r["precip_mm"] for r in rows.values()} == {10.0}
    assert all(station_share(r["source"]) == 1.0 for r in rows.values())


def test_one_weak_station_does_not_replace_the_whole_network(store):
    full, weak = measured([5], rain=38.0), measured([5], rain=15.0, share=0.02)
    store.upsert_series(ZONE, fuse(series(10, 0), full), today_iso=TODAY.isoformat())
    store.upsert_series(ZONE, fuse(series(10, 0), weak), today_iso=TODAY.isoformat())
    assert store.load_rows(ZONE, ago(5), ago(5))[ago(5)]["precip_mm"] == 38.0
    assert store.with_measured_days(ZONE, weak, ago(10), ago(1), 1894.0)[ago(5)]["precip_mm"] == 38.0
    # The other way round, the better answer does come in
    store.upsert_series(ZONE, fuse(series(10, 0), measured([6], rain=15.0, share=0.02)), today_iso=TODAY.isoformat())
    store.upsert_series(ZONE, fuse(series(10, 0), measured([6], rain=38.0)), today_iso=TODAY.isoformat())
    assert store.load_rows(ZONE, ago(6), ago(6))[ago(6)]["precip_mm"] == 38.0


def test_only_the_days_a_station_measured_are_labelled_as_such(store):
    store.upsert_series(ZONE, fuse(series(20, -2), measured([3, 4])), today_iso=TODAY.isoformat(), asked_before=ago(10))
    src = {d: r["source"] for d, r in store.load_rows(ZONE, ago(20), ago(-2)).items()}
    assert [d for d, s in src.items() if "aemet" in s] == [ago(4), ago(3)]
    assert is_settled(src[ago(15)]) and not is_settled(src[ago(8)]) and not is_settled(src[ago(-1)])


def test_going_through_the_store_does_not_move_temperatures(store):
    store.upsert_series(ZONE, fuse(series(35, -10), measured(range(1, 36))), today_iso=TODAY.isoformat())
    for _ in range(4):
        past = store.load_series(ZONE, ago(35), ago(10), require_all_observed=True)
        again = store.merge_series(past, series(10, -10), source_label="open-meteo-live")
        obs = store.with_measured_days(ZONE, {}, again.dates[0], ago(1), 1894.0)
        store.upsert_series(ZONE, fuse(again, obs), today_iso=TODAY.isoformat())
    rows = store.load_rows(ZONE, ago(35), ago(1)).values()
    assert {(round(r["temp_min_c"], 6), r["ref_elevation_m"]) for r in rows} == {(-2.0, 1894.0)}


# --------------------------------------------------------------------------- when the sync asks for 90 days
def test_the_sync_fills_the_old_days_once_and_then_only_the_recent_ones(store, sync):
    need = lambda on=True: sync._needs_full(store, ZONE, TODAY, 90, on)  # noqa: E731
    assert need() and need(False)  # nothing stored
    store.upsert_series(ZONE, fuse(series(90, 0), {}), today_iso=TODAY.isoformat())
    assert need() and not need(False)  # model only: worth asking only if AEMET can answer
    store.upsert_series(ZONE, fuse(series(35, 0), measured(range(1, 36))), today_iso=TODAY.isoformat())
    assert need()  # stations only in the last 35 days
    some = [k for k in range(1, 91) if k not in (40, 41)]
    store.upsert_series(ZONE, fuse(series(90, 0), measured(some)), today_iso=TODAY.isoformat(), asked_before=ago(10))
    assert not need()  # two days nobody measured are not asked for ever
    with sqlite3.connect(store.db_path) as conn:
        conn.execute("UPDATE daily_weather SET temp_min_c = NULL WHERE date = ?", (ago(60),))
    assert need(False)


def test_rows_written_before_each_day_had_its_label_are_asked_again(store, sync):
    old = series(90, 0, source="aemet+open-meteo-live+oro")
    store.upsert_series(ZONE, old, today_iso=TODAY.isoformat())
    assert sync._needs_full(store, ZONE, TODAY, 90, True)
    store.upsert_series(ZONE, fuse(series(28, 0, rain=1.0), {}), today_iso=TODAY.isoformat())
    assert store.load_rows(ZONE, ago(5), ago(5))[ago(5)]["precip_mm"] == 2.0  # and meanwhile they are respected


# --------------------------------------------------------------------------- forecast frost, gaps and emergency filling
def test_the_series_ends_at_the_station_altitude_with_or_without_stations():
    with_obs, without = fuse(series(5, -5), measured([1])), fuse(series(5, -5), {})
    assert with_obs.ref_elevation_m == without.ref_elevation_m == 1894.0
    assert with_obs.temp_min_c[-1] == pytest.approx(without.temp_min_c[-1]) == pytest.approx(3.0 - 0.0065 * 594)
    assert not without.source.startswith("aemet") and with_obs.source == "aemet+open-meteo-live"


def _payload(rain, soil=None):
    n = len(rain)
    f = lambda v: [v] * n  # noqa: E731
    return {"elevation": 1300.0, "daily": {
        "time": [ago(n - 1 - i) for i in range(n)], "precipitation_sum": rain, "temperature_2m_mean": f(9.0), "temperature_2m_min": f(4.0),
        "et0_fao_evapotranspiration": f(1.0), "wind_speed_10m_mean": f(8.0), "wind_speed_10m_max": f(12.0), "wind_direction_10m_dominant": f(300.0)},
        "hourly": {"soil_temperature_6cm": f(9.0) * 24, "soil_moisture_1_to_3cm": [v for v in (soil or f(0.4)) for _ in range(24)]}}


def test_an_empty_day_is_never_a_dry_day():
    s = open_meteo._parse_open_meteo_payload(_payload([10.0] * 5 + [None] + [10.0] * 4 + [None, None]), 1300.0, "open-meteo-live")
    assert len(s.dates) == 10 and s.precip_mm.tolist() == [10.0] * 10  # the end does not exist; the middle, like the rest
    with pytest.raises(ValueError):
        open_meteo._parse_open_meteo_payload(_payload([10.0, None, None, 10.0]), 1300.0, "open-meteo-live")
    s = open_meteo._parse_open_meteo_payload(_payload([1.0] * 6, soil=[0.4] * 4 + [None] * 2), 1300.0, "open-meteo-live")
    assert s.soil_moisture == pytest.approx(np.full(6, 0.4))


def test_the_emergency_filling_moves_each_day_to_the_altitude_of_the_series(store):
    store.upsert_series(ZONE, fuse(series(28, 0), measured(range(1, 29))), today_iso=TODAY.isoformat())
    base = series(28, -10, source="climatologia-m11", elev=1000.0)
    s = store.load_stitched_with_fallback(ZONE, base)
    assert s.ref_elevation_m == 1000.0 and s.temp_min_c[5] == pytest.approx(-2.0 + 0.0065 * 894)


def test_yesterday_is_completed_between_two_runs_that_do_not_share_a_disk(tmp_path, monkeypatch):
    kept = {}

    class Documents:
        def get(self, key):
            return kept.get(key, (None, 0))

        def put(self, key, data, version):
            kept[key] = (data, version + 1)

    class Client:
        def __init__(self, now):
            self.now = now

        def get_current_observations(self, idema):  # the last 24 hours
            return [{"fint": (self.now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:00:00"), "prec": 1.0, "ta": 5.0} for h in range(24)]

    monkeypatch.setattr(aemet, "documents_from_env", Documents)
    now = datetime.now().replace(hour=5, minute=0, second=0, microsecond=0)
    yesterday = (now.date() - timedelta(days=1)).isoformat()
    for k, disk in ((1, "a"), (0, "b")):
        (tmp_path / disk).mkdir()
        hours = aemet._update_hourly_archive(Client(now - timedelta(days=k)), "2462", tmp_path / disk)
    assert aemet._daily_from_hourly(hours)[yesterday]["precip_mm"] == pytest.approx(24.0)


# --------------------------------------------------------------------------- the live map
@pytest.fixture
def live(tmp_path, monkeypatch):
    """A zone with its own store and a weather model that answers whatever the test says."""
    today = date.today()
    world = {"rain": 1.0, "down": False, "calls": []}

    def fetch(lat, lon, target, lookback_days=28, forecast_days=0, **kwargs):
        world["calls"].append((target, lookback_days))
        if world["down"]:
            raise ConnectionError("down")
        k = (today - date.fromisoformat(target)).days
        return series(k + lookback_days, k - forecast_days, rain=world["rain"], today=today)

    monkeypatch.setattr(engine_mod, "fetch_open_meteo_series", fetch)
    monkeypatch.setattr(engine_mod, "AEMETClient", lambda: type("C", (), {"is_configured": False})())
    zone = "sierra_rincon"
    eng = BoletusEngine(pilot_dir=ROOT / "data" / "zones" / zone, cfg=load_zones_config()[zone])
    eng._weather_store = WeatherHistoryStore(tmp_path / "live.db", cache_ttl_seconds=0)
    return eng, world, today, zone


def _rain(eng, today, k=0):
    return float(eng.get_weather((today + timedelta(days=k)).isoformat(), use_live_weather=True).precip_mm.sum())


def test_what_was_loaded_before_the_morning_sync_does_not_last_all_day(live, monkeypatch):
    eng, world, today, zone = live
    now = [1_800_000_000.0]
    monkeypatch.setattr(engine_mod.time, "time", lambda: now[0])
    assert _rain(eng, today) == pytest.approx(29.0, abs=0.1)
    synced = aemet.fuse_aemet_with_open_meteo(series(30, -14, rain=1.0, today=today), {
        ago(k, today): {"precip_mm": 5.0, "station_share": 1.0} for k in range(1, 31)}, station_elev_m=1030.0)
    eng._weather_store.upsert_series(zone, synced)
    assert _rain(eng, today) == pytest.approx(29.0, abs=0.1)  # same edition: the page does not change while it is being read
    now[0] += 1300
    assert _rain(eng, today) == pytest.approx(28 * 5.0 + 1.0, abs=0.1)
    assert all(k.startswith(engine_mod.live_edition()) for k in eng._weather_cache if k.startswith("live"))


def test_no_day_is_lost_when_the_page_starts_several_days_ahead(live):
    eng, world, today, zone = live
    _rain(eng, today)
    for k in (5, 7):
        s = eng.get_weather((today + timedelta(days=k)).isoformat(), use_live_weather=True)
        steps = np.diff([date.fromisoformat(d).toordinal() for d in s.dates])
        assert len(s.dates) == 29 and (steps == 1).all()


def test_stored_measurements_are_used_when_the_stations_do_not_answer(live):
    eng, world, today, zone = live
    obs = {ago(k, today): {"precip_mm": 6.0, "station_share": 1.0} for k in range(2, 31)}  # yesterday is still missing
    eng._weather_store.upsert_series(
        zone, aemet.fuse_aemet_with_open_meteo(series(30, 2, today=today), obs, station_elev_m=1030.0), today_iso=today.isoformat())
    assert _rain(eng, today) == pytest.approx(27 * 6.0 + 2 * 1.0, abs=0.1)


def test_the_map_works_with_the_database_down(live, monkeypatch):
    eng, world, today, zone = live
    monkeypatch.setattr(eng, "_weather_store", type("Down", (), {"__getattr__": lambda s, n: (_ for _ in ()).throw(RuntimeError("503"))})())
    assert _rain(eng, today) == pytest.approx(29.0, abs=0.1)


def test_a_service_that_does_not_answer_is_asked_once_not_once_per_page(live):
    eng, world, today, zone = live
    world["down"] = True
    for k in range(4):
        assert "climatolog" in eng.get_weather((today + timedelta(days=k)).isoformat(), use_live_weather=True).source
    assert len(world["calls"]) == 1


def test_a_short_network_cut_is_over_in_three_minutes(live, monkeypatch):
    eng, world, today, zone = live
    now = {"time": 1_800_000_000.0, "monotonic": 5_000.0}
    for name in now:
        monkeypatch.setattr(engine_mod.time, name, lambda name=name: now[name])
    world["down"] = True
    assert "climatolog" in eng.get_weather(today.isoformat(), use_live_weather=True).source
    world["down"] = False
    for name in now:
        now[name] += 181
    assert _rain(eng, today) == pytest.approx(29.0, abs=0.1)


def test_one_zone_without_stations_does_not_leave_the_others_without_theirs():
    p = engine_mod._Pause(600.0, zones_to_stop_all=2)
    p.failed("cantalojas_galve")
    assert p.active("cantalojas_galve") and not p.active("sierra_oeste")
    p.failed("burgos_pinares")
    assert p.active("sierra_oeste")


def test_today_is_the_day_it_is_in_spain():
    use_madrid_time()
    # 23:30 UTC on 1 July is already the 2nd in Madrid
    assert date.fromtimestamp(datetime.fromisoformat("2026-07-01T23:30:00+00:00").timestamp()).isoformat() == "2026-07-02"
    assert engine_mod._local_day("2026-12-31T23:10:00Z") == "2027-01-01"


# --------------------------------------------------------------------------- the boletus formula
def _day(profile, **changes):
    base = dict(soil_temp_c=14.0, api_mm=60.0, soil_moisture=0.30, thermal_shock_score=0.9, rain_29d_mm=80.0)
    micro = {k: np.atleast_1d(np.asarray(v, float)) for k, v in {**base, **changes}.items()}
    return compute_dynamic_fruiting(np.ones(1), micro, profile)["dynamic_fruiting"]


@pytest.mark.parametrize("species", shadow.SPECIES)
def test_more_water_never_lowers_a_boletus_and_only_a_dry_month_or_the_cold_bring_it_to_zero(species):
    p = load_species_profiles()[species]
    assert (np.diff(_day(p, soil_moisture=np.linspace(0.05, 0.52, 200))) >= -1e-6).all()
    assert (np.diff(_day(p, api_mm=np.linspace(0, 300, 200))) >= -1e-6).all()
    assert _day(p, soil_moisture=0.08)[0] > 0.3  # dry topsoil after a wet month: worse, not impossible
    assert _day(p, soil_moisture=0.08, api_mm=0.0, thermal_shock_score=0.0, rain_29d_mm=0.0)[0] == 0.0
    warm = p["soil_temp_c"]["min"]
    cold = _day(p, soil_temp_c=np.linspace(warm - 2, warm + 3, 501))
    assert cold[0] == 0.0 and np.abs(np.diff(cold)).max() < 0.02  # no steps


def test_the_log_keeps_the_formula_apart_from_the_blend():
    eng = MultiZoneEngine().engines["guadarrama_lozoya"]
    today = date.today().isoformat()
    alone = eng.formula_alone("edulis", today, today)["dynamic_fruiting"]
    assert "when_factor" not in eng.formula_alone("edulis", today, today) and alone.shape == eng.static["dem"].shape
    assert when_blend.FORMULA_ID != when_blend.TABLES_ID


def test_what_is_normal_in_the_new_comarcas_cannot_change_unnoticed(tmp_path, monkeypatch):
    assert "cantalojas_galve" in shadow.load_model()["zones"]
    other = tmp_path / "n.npz"
    other.write_bytes(shadow.ADDED_ZONES_PATH.read_bytes() + b"x")
    monkeypatch.setattr(shadow, "ADDED_ZONES_PATH", other)
    assert "cantalojas_galve" not in shadow._with_added_zones({"zones": np.array(["a"])})["zones"]

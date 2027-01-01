"""One answer for each question, wherever it is asked, and memory for the ten comarcas."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import gc
import json

import numpy as np
import pytest

from boletus_madrid.config import load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import utm30n_to_wgs84
from boletus_madrid.model import engine as engine_mod
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.model.map_memory import MEMORY, MapCache, MapMemory
from boletus_madrid.model.suitability import frost_guard, wind_guard
from boletus_madrid.weather import open_meteo, store
from boletus_madrid.weather.downscale import downscale_microclimate, terrain_terms
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

ZONE, OTHER = "guadarrama_lozoya", "alto_guadarrama"
TODAY = date(2026, 10, 20)
DAY = TODAY.isoformat()


def ahead(k: int) -> str:
    return (TODAY + timedelta(days=k)).isoformat()


class Today(date):
    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


def fill(eng, year=2024):
    """A real autumn of the archive, stored as the morning sync leaves it."""
    days = [TODAY + timedelta(days=k) for k in range(-130, 15)]
    archive = eng._load_10y_archive()
    t, tn, rain, wind, et0 = np.array([archive["records"][d.replace(year=year).isoformat()] for d in days], float).T
    eng._weather_store.upsert_series(eng.cfg.zone_id, DailyWeatherSeries(
        dates=[d.isoformat() for d in days], precip_mm=rain, temp_2m_c=t, soil_temp_c=t, soil_moisture=np.full(len(days), 0.27),
        wind_kmh=wind, et0_mm=et0, ref_elevation_m=archive["elevation_m"], source="open-meteo-live", temp_min_c=tn), today_iso=DAY)


@pytest.fixture
def no_network(monkeypatch):
    def down(*_, **__):
        raise ConnectionError("sin red")

    monkeypatch.setattr(engine_mod, "fetch_open_meteo_series", down)


@pytest.fixture
def autumn(monkeypatch, tmp_path, no_network):
    """The app on 20 October 2026, just after the sync, with nothing kept from other tests."""
    from boletus_madrid.api import server

    for mod in (engine_mod, store, open_meteo, server):
        monkeypatch.setattr(mod, "date", Today)
    for mod in (store, open_meteo):
        monkeypatch.setattr(mod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(engine_mod, "_local_day", lambda _: DAY)
    monkeypatch.setattr(store, "DEFAULT_WEATHER_DB", tmp_path / "w.db")
    multi = MultiZoneEngine(findings_store=FindingsStore(db_path=tmp_path / "f.db"))
    fill(multi.engines[ZONE])
    return multi


# --------------------------------------------------------------------------- memory
def test_all_the_caches_share_one_limit():
    memory = MapMemory(max_mb=1.0)
    a, b = MapCache(memory=memory), MapCache(memory=memory)
    half = lambda: np.zeros(100_000, np.float32)  # noqa: E731
    a["old"], b["x"] = half(), half()
    assert "old" in a and memory.used_bytes == 800_000  # asking for it makes it the most recent
    a["new"] = half()
    assert list(a) == ["old", "new"] and "x" not in b and memory.used_bytes <= memory.max_bytes
    shared = half()
    a.clear()
    b["1"], b["2"] = {"m": shared}, {"m": shared[:10]}
    assert memory.used_bytes == 400_000  # the same map twice takes the room of one
    del b
    gc.collect()
    a["y"] = np.zeros(1, np.float32)
    assert memory.used_bytes == 4  # nobody uses that cache any more


def test_what_costs_ten_times_more_goes_later():
    memory = MapMemory(max_mb=1.0)
    costly, cheap = MapCache(memory=memory, lives=2), MapCache(memory=memory)
    costly["week"] = np.zeros(100_000, np.float32)
    seen = []
    for k in range(6):
        cheap[k] = np.zeros(100_000, np.float32)
        seen.append(len(costly))
    assert seen[0] == 1 and seen[-1] == 0 and sum(seen) > 2


def test_ten_comarcas_fit_and_scores_do_not_change(autumn, monkeypatch):
    before = autumn.engines[ZONE].evaluate("edulis", DAY, "dry_windy")["final_suitability"].copy()
    monkeypatch.setattr(MEMORY, "max_bytes", int(60e6))
    for zone in (ZONE, OTHER):
        for sp in ("edulis", "niscalo"):
            for k in range(1, 7):
                autumn.engines[zone].evaluate(sp, ahead(k), "dry_windy")
                assert MEMORY.used_bytes <= 60e6
        for hour in range(24):
            autumn.engines[zone].get_instant_sun(DAY, hour)
    assert MEMORY.used_bytes <= 60e6 and not isinstance(autumn.engines[ZONE]._sun_cache, dict)
    assert np.array_equal(autumn.engines[ZONE].evaluate("edulis", DAY, "dry_windy")["final_suitability"], before)


def test_species_share_the_maps_that_are_the_same(autumn):
    eng = autumn.engines[ZONE]
    a, b, c = (eng.evaluate(sp, DAY, "dry_windy") for sp in ("edulis", "aereus", "niscalo"))
    for name in ("soil_temp_c", "soil_moisture", "api_mm", "air_temp_min_c", "effective_wind_kmh"):
        assert a[name] is b[name] is c[name]
    assert a["thermal_shock_score"] is b["thermal_shock_score"] is not c["thermal_shock_score"]
    assert a["season_score"].strides == a["findings_boost_pct"].strides == (0, 0)


def test_threads_that_want_the_same_map_compute_it_once(autumn, monkeypatch):
    calls = []
    formula = engine_mod.compute_dynamic_fruiting
    monkeypatch.setattr(engine_mod, "compute_dynamic_fruiting", lambda *a, **k: calls.append(1) or formula(*a, **k))
    with ThreadPoolExecutor(4) as pool:
        maps = list(pool.map(lambda _: autumn.engines[ZONE].evaluate("edulis", DAY, "dry_windy")["final_suitability"], range(8)))
    assert len(calls) == 1 and all(m is maps[0] for m in maps)


def test_what_was_being_computed_when_the_cache_was_emptied_is_not_kept():
    cache = MapCache(memory=MapMemory(1.0))
    assert cache.get_or_make("k", lambda: cache.clear() or 7) == 7 and "k" not in cache
    with pytest.raises(ZeroDivisionError):
        cache.get_or_make("k", lambda: 1 / 0)
    assert cache.get_or_make("k", lambda: 8) == 8 == cache["k"]


def test_the_terrain_prepared_once_gives_the_same_maps(autumn):
    eng = autumn.engines[ZONE]
    for sp in ("edulis", "niscalo", "cardo"):
        for w in eng._typical_years(DAY, "climatology_2y"):
            key, profile = "solar_mid_autumn", eng.profiles[sp]
            whole = downscale_microclimate(eng.static, w, solar_key=key, profile=profile)
            ready = downscale_microclimate(eng.static, w, solar_key=key, profile=profile, terrain=terrain_terms(eng.static, w.ref_elevation_m, key))
            split = eng._microclimate(w, key, profile)
            assert set(whole) == set(ready) == set(split)
            assert all(np.array_equal(whole[k], ready[k]) and np.array_equal(whole[k], split[k]) for k in whole)


# --------------------------------------------------------------------------- the calendar
@pytest.fixture
def client(autumn, tmp_path, monkeypatch):
    from boletus_madrid.api.server import create_app

    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    return create_app(engine=autumn, account_path=tmp_path / "account.json").test_client()


def calendar(client, zone=ZONE, species="edulis", year=2026, month=10, live="true"):
    res = client.get(f"/api/account/calendar?zone={zone}&species={species}&year={year}&month={month}&live={live}")
    assert res.status_code == 200, res.get_json()
    return res.get_json()


def test_usual_weather_is_never_shown_as_a_forecast(client, autumn, monkeypatch):
    """With every service down and nothing stored, the calendar said «live», «Alta» and «según la previsión activa»."""
    kept = []
    weather = autumn.engines[OTHER]._weather_store
    monkeypatch.setattr(weather, "has_forecast_snapshot_today", lambda *a, **k: True)
    monkeypatch.setattr(weather, "upsert_calendar_forecasts", lambda **k: kept.append(k))
    for plan in ("pro", "explorer"):
        client.post("/api/account/profile", json={"plan": plan})
        cal = calendar(client, OTHER)
        coming = [d for d in cal["days"] if DAY <= d["date"] <= ahead(10)]
        assert {d["scenario"] for d in coming} == {"climatology"} and not any(d["is_forecast"] for d in coming)
        assert "previsión meteorológica activa" not in cal["recommendation"] and cal["forecast_unavailable"] is True
        assert all(d["confidence_level"] is None and d["motor_pct"] is None for d in coming)
        assert cal["forecast_drift"]["available"] is False
    assert not kept  # and the history everybody shares keeps what the sync wrote
    client.post("/api/account/profile", json={"plan": "pro"})
    good = calendar(client)
    assert good["forecast_unavailable"] is False and sum(d["is_forecast"] for d in good["days"]) == 11


def test_a_zone_without_map_gets_a_clear_answer(client):
    """«Mi zona de Lugo» used to show the 15.529 good hectares of Lozoya."""
    made = client.post("/api/account/custom-zones", json={"name": "Lugo", "center_lon": -7.5, "center_lat": 43.0, "radius_km": 2.0})
    zone = made.get_json()["custom_zone"]["id"]
    for path in ("summary", "forecast", "improving_sectors", "account/calendar"):
        res = client.get(f"/api/{path}?zone={zone}&species=edulis&date={DAY}&scenario=dry_windy&live=false")
        assert res.status_code == 400 and res.get_json()["code"] == "fuera_de_cobertura", path
        assert res.get_json()["error"] == "Tu zona queda fuera de las comarcas que cubrimos."
    inside = client.post("/api/account/custom-zones", json={"name": "Morcuera", "center_lon": -3.83, "center_lat": 40.86, "radius_km": 1.0})
    ok = client.get(f"/api/summary?zone={inside.get_json()['custom_zone']['id']}&species=edulis&date={DAY}&scenario=autumn_bloom&live=false")
    assert ok.status_code == 200 and 0 < ok.get_json()["stats"]["optimal_harvestable_ha"] <= 320


def models(folder, issued: str, gap_c: float) -> None:
    """The comparison of two weather models as a machine leaves it on its disk."""
    bb = load_zones_config()[ZONE].bbox_wgs84
    days = [(date.fromisoformat(issued) + timedelta(days=k)).isoformat() for k in range(16)]
    daily = {"time": days}
    for name, shift in (("ecmwf_aifs025_single", gap_c), ("ecmwf_ifs025", 0.0)):
        daily[f"temperature_2m_mean_{name}"], daily[f"precipitation_sum_{name}"] = [10.0 + shift] * 16, [1.0] * 16
    path = folder / "weather_cache" / f"openmeteo_aifs_ifs_{(bb.min_lat + bb.max_lat) / 2:.3f}_{(bb.min_lon + bb.max_lon) / 2:.3f}_{issued}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"daily": daily}))


def margins(days):
    return {d["date"]: (d.get("uncertainty_pct"), d.get("confidence_level"), d.get("band_low_pct")) for d in days if DAY < d["date"] <= ahead(10)}


def curve(client, **extra):
    query = "&".join(f"{k}={v}" for k, v in extra.items())
    return client.get(f"/api/forecast?zone={ZONE}&species=edulis&date={DAY}&live=true&{query}").get_json()


def test_curve_and_calendar_say_the_same_about_the_forecast(client, autumn, tmp_path):
    client.post("/api/account/profile", json={"plan": "pro"})
    # 1) What the morning sync stored, on a server that never saw the weather models. The curve said nothing
    eng = autumn.engines[ZONE]
    eng._weather_store.upsert_calendar_forecasts(ZONE, "edulis", DAY, [
        {"target_date": ahead(k), "suitability_pct": 50.0, "uncertainty_pct": 3.0 + k / 2, "confidence_level": "media"} for k in range(11)])
    fc, cal = curve(client), calendar(client)
    assert margins(fc["days"]) == margins(cal["days"]) and fc["confidence_summary"]["has_ai_spread"] is True
    assert margins(fc["days"])[ahead(6)][:2] == (6.0, "media")
    # 2) A comparison from nine days ago says nothing about today's forecast: still what the sync stored
    models(tmp_path, ahead(-9), 9.0)
    eng.invalidate_cache()
    assert margins(curve(client)["days"]) == margins(calendar(client)["days"]) == margins(fc["days"])
    # 3) Today's, in both
    models(tmp_path, DAY, 0.1)
    eng.invalidate_cache()
    fresh = margins(curve(client)["days"])
    assert fresh == margins(calendar(client)["days"]) != margins(fc["days"]) and None not in fresh[ahead(3)]


def test_the_margin_looks_at_the_soil_of_the_place(client, autumn, tmp_path):
    """A slope about to freeze used to get the margin of the average soil of the comarca."""
    models(tmp_path, DAY, 0.1)
    eng, day = autumn.engines[ZONE], ahead(10)
    res = eng.evaluate("edulis", day, use_live_weather=True, base_date=DAY)
    low = eng.profiles["edulis"]["soil_temp_c"]["min"]
    ok = (eng.legal_grid(day) != 0) & (res["final_suitability"] > 0.02)
    near = np.argmin(np.where(ok, np.abs(res["soil_temp_c"] - low), 99.0))
    warm = np.argmax(np.where(ok, res["soil_temp_c"], -99.0))
    got = []
    for cell in (near, warm):
        r, c = divmod(int(cell), eng.grid.width)
        x, y = eng.grid.rowcol_to_xy(np.array([r]), np.array([c]))
        lon, lat = (float(v[0]) for v in utm30n_to_wgs84(x, y))
        got.append(curve(client, lon=lon, lat=lat)["days"][10])
    assert abs(float(res["soil_temp_c"].ravel()[near]) - low) < 0.5 < float(res["soil_temp_c"].ravel()[warm]) - low
    assert got[0]["uncertainty_pct"] > got[1]["uncertainty_pct"] + 3 and got[0]["confidence_level"] == "baja"


def test_the_calendar_links_to_the_same_number(client, autumn):
    """10 November said 91 % in the calendar and 83 % on the card its own link opened."""
    eng = autumn.engines[ZONE]
    for species, month in (("edulis", 11), ("niscalo", 9)):
        for d in calendar(client, species=species, year=2027, month=month, live="false")["days"]:
            shown = {w: d["historical_by_window"][w] for w in ("10y", "5y", "2y")}
            assert d["suitability_pct"] == shown["10y"]["pct"] and shown["10y"]["low"] <= shown["10y"]["pct"] <= shown["10y"]["high"]
            if d["day"] % 6 == 1:
                card = eng.inspect_point(d["target_lon"], d["target_lat"], species, d["date"], "climatology_10y")
                assert card["scores"]["final_suitability_pct"] == d["suitability_pct"], d["date"]
                for window, band in shown.items():
                    best = autumn.forecast_evolution(species, d["date"], 1, f"climatology_{window}", zone_id=ZONE)["days"][0]
                    assert best["max_suitability_pct"] == band["pct"], (window, d["date"])


# --------------------------------------------------------------------------- two comarcas side by side
def test_card_and_curve_choose_the_same_comarca(autumn):
    """In the strip Urbión and Burgos share, the card said 0 and the curve 76.5, after loading the ten comarcas."""
    seen = set()
    for lat in (41.96, 41.99, 42.0311, 42.05):
        for zone in ("burgos_pinares", "soria_urbion", None):
            where = dict(lon=-2.96028, lat=lat, species="edulis", zone_id=zone, scenario="autumn_bloom")
            card = autumn.inspect_point(**where, target_date=DAY, base_date=DAY)
            days = autumn.forecast_evolution(**where, base_date=DAY, days=3)
            assert card["zone_id"] == days["zone_id"] == (zone or card["zone_id"])
            assert days["days"][0].get("point_suitability_pct", 0.0) == card["scores"]["final_suitability_pct"]
            seen.add((lat, card["scores"]["final_suitability_pct"]))
    assert len(seen) > 4  # they do differ from one comarca to the other
    assert set(autumn.engines.loaded_keys()) == {ZONE, "burgos_pinares", "soria_urbion"}


# --------------------------------------------------------------------------- the whole curve, or none of it
def test_a_failed_read_does_not_leave_half_a_curve(autumn, monkeypatch):
    """One of the two reads of the months before failed, and six of the eleven days kept another formula all day."""
    eng = autumn.engines[ZONE]
    clock, down = [1000.0], [True]
    monkeypatch.setattr(engine_mod.time, "monotonic", lambda: clock[0])
    read, blocks = eng._weather_store.load_rows, []

    def flaky(zone, first, last):
        if (date.fromisoformat(last) - date.fromisoformat(first)).days == 95:  # a block of the months before
            blocks.append(first)
            if down[0] and first != blocks[0]:
                raise RuntimeError("503")
        return read(zone, first, last)

    monkeypatch.setattr(eng._weather_store, "load_rows", flaky)

    def look():
        fc = eng.forecast_evolution("reticulatus", DAY, 10, use_live_weather=True)
        blended = ["when_factor" in eng.evaluate("reticulatus", ahead(k), use_live_weather=True, base_date=DAY) for k in range(11)]
        best = eng.find_improving_sectors("reticulatus", DAY, 10, use_live_weather=True)["sectors"][0]["today_pct"]
        return [d["max_suitability_pct"] for d in fc["days"]], blended, best

    curve_down, blended, best_down = look()
    assert blended == [False] * 11 and len(set(blocks)) == 2
    clock[0] += 61
    down[0] = False
    curve_up, blended, best_up = look()
    assert blended == [True] * 11 and best_up != best_down
    assert all(a != b for a, b in zip(curve_down, curve_up))  # and the bad ones did not stay


def test_what_improves_most_peaks_when_its_curve_does(autumn):
    """Only days 0, 3, 6 and 10 were looked at: «peak 62.7 on day 3» where the curve read 64.2 on day 2."""
    eng = autumn.engines[OTHER]
    fill(eng, year=2020)
    for species, best_day in (("edulis", 2), ("niscalo", 8)):
        sectors = eng.find_improving_sectors(species, DAY, 10, use_live_weather=True)["sectors"]
        assert best_day in {s["peak_day_offset"] for s in sectors}
        for s in sectors:
            days = eng.forecast_evolution(species, DAY, 10, use_live_weather=True, lon=s["lon"], lat=s["lat"])["days"]
            assert s["future_peak_pct"] == max(d["point_suitability_pct"] for d in days)
            assert days[s["peak_day_offset"]]["point_suitability_pct"] == s["future_peak_pct"]


# --------------------------------------------------------------------------- what the place lacks
def test_the_card_blames_what_really_brings_the_score_to_zero(autumn):
    """On a slope of 55 degrees with a score of 0 the card said «rain of the last 25 days»."""
    eng = autumn.engines[ZONE]
    res = eng.evaluate("edulis", DAY, scenario="autumn_bloom")
    good = (res["host_score"] > 0.5) & (res["elev_score"] > 0.9) & (res["fcc_score"] > 0.9) & (res["ph_score"] > 0.9)
    r, c = np.argwhere(good & (res["slope_score"] <= 0.01))[0]
    x, y = eng.grid.rowcol_to_xy(np.array([r]), np.array([c]))
    lon, lat = (float(v[0]) for v in utm30n_to_wgs84(x, y))
    scores = eng.inspect_point(lon, lat, "edulis", DAY, scenario="autumn_bloom")["scores"]
    assert scores["final_suitability_pct"] == 0 and scores["limiting_factor"] == "Pendiente"


def test_frost_appears_only_on_the_days_it_takes_something_away():
    niscalo = load_species_profiles()["niscalo"]
    lo = float(niscalo["frost_soil_ramp"][0])
    assert frost_guard(lo + 5, niscalo) == 1.0 and frost_guard(lo - 2.5, niscalo) == 0.0
    assert wind_guard(10.0) == 1.0 and wind_guard(80.0) == 0.25

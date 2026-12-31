"""Boletus dates: half the formula, half the frozen model. Same slopes, same scale, same season limit."""

from datetime import date, timedelta
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from boletus_madrid.config import load_zones_config
from boletus_madrid.model import shadow, when_blend as wb
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

ROOT = Path(__file__).resolve().parents[1]
ZONE = "guadarrama_lozoya"
DAY = date(2024, 10, 30)
BOLETUS, OTHERS = shadow.SPECIES, ("niscalo", "cardo")


@pytest.fixture(scope="module")
def engine():
    """Lozoya with four real months of 2024 stored, as the daily sync leaves them."""
    eng = MultiZoneEngine().engines[ZONE]
    archive = eng._load_10y_archive()
    n = 140
    days = [(date(2024, 7, 1) + timedelta(days=i)).isoformat() for i in range(n)]
    t, tn, rain, wind, et0 = np.array([archive["records"][d] for d in days], float).T
    eng._weather_store.upsert_series(ZONE, DailyWeatherSeries(
        dates=days, precip_mm=rain, temp_2m_c=t, soil_temp_c=t, soil_moisture=np.full(n, 0.28), wind_kmh=wind, et0_mm=et0,
        ref_elevation_m=archive["elevation_m"], source="open-meteo-live", temp_min_c=tn), today_iso="2024-11-25")
    yield eng
    eng.invalidate_cache()


def look(eng, species, blended=True, day=DAY):
    eng.invalidate_cache()
    profile = eng.profiles[species]
    kept = profile.get("when_blend")
    if not blended:
        profile["when_blend"] = False
    try:
        return eng.evaluate(species, day.isoformat(), use_live_weather=True)
    finally:
        profile["when_blend"] = kept
        eng.invalidate_cache()


def test_the_tables_are_the_ones_that_were_tested():
    assert wb.file_sha256() == wb.TABLES_SHA256, "Unas tablas congeladas no se editan: crea una versión nueva"
    t = wb.load_tables()
    assert set(t["species"]) == set(BOLETUS) and t["frozen_model"] == shadow.MODEL_ID and t["frozen_weight"] == 0.5
    # Same opinion, no change; and it can halve or double the score, never more
    assert [round(wb.factor(*a), 3) for a in ((0.4, 0.4), (0.0, 0.0), (0.5, 1.0), (0.9, 0.1), (0.0, 1.0), (1.0, 0.0))] == [1.0, 1.0, 1.312, 0.667, 2.0, 0.615]


def test_slopes_keep_their_order_and_the_limits_hold(engine):
    for species in BOLETUS:
        old, new = look(engine, species, False)["dynamic_fruiting"].ravel(), look(engine, species)
        k, limit = float(new["when_factor"].flat[0]), float(new["season_score"].flat[0])
        got = new["dynamic_fruiting"].ravel()
        assert k != 1.0 and 0.5 <= k <= 2.0
        assert np.allclose(got, np.minimum(old * k, limit), atol=1e-5)
        assert (got[old == 0] == 0).all() and got.max() <= limit + 1e-6
        assert new["when_factor"].strides == (0, 0), "Un solo número no debe ocupar un mapa entero"


def test_out_of_season_stays_out_of_season(engine):
    """However good the last three months were, the season limit holds."""
    engine.invalidate_cache()
    habitat = np.ones((2, 2), np.float32)
    out = wb.apply({"dynamic_fruiting": np.full((2, 2), 0.1, np.float32)}, habitat, 2.0, 0.1, 1.0)
    assert out["dynamic_fruiting"].max() <= 0.1 + 1e-6


def test_niscalo_and_cardo_do_not_change(engine):
    for species in OTHERS:
        assert np.array_equal(look(engine, species)["final_suitability"], look(engine, species, False)["final_suitability"])
        assert "when_factor" not in look(engine, species)


def test_without_three_months_of_weather_the_app_works_as_before(engine):
    early = date(2024, 8, 20)  # only 50 days are stored before it
    a, b = look(engine, "edulis", True, early), look(engine, "edulis", False, early)
    assert "when_factor" not in a and np.array_equal(a["final_suitability"], b["final_suitability"])


def test_the_card_explains_it(engine):
    engine.invalidate_cache()
    for species, there in (("edulis", True), ("niscalo", False)):
        card = engine.inspect_point(-3.8515, 40.848, species, DAY.isoformat(), use_live_weather=True)
        assert ("Últimos tres meses" in card["scores"]["breakdown_pct"]) is there
    for f in ("web/app.js", "mobile/src/screens/MapScreen.tsx"):
        assert (ROOT / f).read_text(encoding="utf-8").count('"Últimos tres meses"') == 2, f
    assert "Últimos tres meses" in (ROOT / "src/boletus_madrid/recolector/plain.py").read_text(encoding="utf-8")


def test_the_scale_means_the_same():
    """As many good days as before over ten years: 55 % is still as hard to reach."""
    eng = MultiZoneEngine().engines[ZONE]
    before, after = [], []
    for k in range(3, 365, 9):
        day = date(2025, 1, 1) + timedelta(days=k)
        for w in eng._typical_years(day.isoformat(), "climatology_10y"):
            doy = day.timetuple().tm_yday
            ref, limit = wb.reference_fruiting(ZONE, w, eng.profiles["edulis"], doy)
            level = wb.level_in_past_year(ZONE, "edulis", int(w.dates[-1][:4]), doy)
            before.append(ref)
            after.append(min(ref * wb.factor(ref, level), limit))
    assert abs(np.mean(np.array(before) >= 0.55) - np.mean(np.array(after) >= 0.55)) < 0.06


def test_the_usual_curve_does_not_jump():
    """The first version of the blend went from 53 to 29 overnight when the formula was close to 0."""
    eng = MultiZoneEngine().engines[ZONE]
    curve = [v["10y"]["pct"] for m in (10, 11) for v in eng.compute_historical_multi_year_bands("pinophilus", 2027, m)["by_date"].values()]
    assert max(abs(np.diff(curve))) < 10


def test_every_comarca_has_past_years_without_steps():
    for zone in load_zones_config():
        level = [wb.level_in_past_year(zone, "edulis", 2022, d) for d in range(230, 340)]
        assert all(0 <= v <= 1 for v in level) and max(level) > 0
    assert wb.level_in_past_year(ZONE, "edulis", 1999, 300) is None and wb.level_in_past_year("custom_x", "edulis", 2022, 300) is None


def test_the_sync_logs_the_factor(engine, monkeypatch):
    spec = importlib.util.spec_from_file_location("sync_ws2", ROOT / "scripts" / "sync_weather_store.py")
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)
    monkeypatch.setattr("boletus_madrid.weather.open_meteo.load_ai_ensemble_divergence", lambda **_: {})
    sync._prerecord_calendar_snapshots(engine._weather_store, [ZONE], ["edulis", "niscalo"], date(2024, 11, 5))
    rows = engine._weather_store.load_shadow_predictions(ZONE, model_id=wb.TABLES_ID)
    assert {r["species"] for r in rows} == {"edulis"} and len(rows) == 11 and all(0.5 <= r["score"] <= 2 for r in rows)


def test_backfill_detects_null_tmin_in_90d_shadow_window(tmp_path):
    """An old observed row with temp_min_c=NULL in days -90..-36 must trigger a 90d backfill."""
    import sqlite3
    from boletus_madrid.weather.store import WeatherHistoryStore

    spec = importlib.util.spec_from_file_location("sync_ws_bf", ROOT / "scripts" / "sync_weather_store.py")
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)

    store = WeatherHistoryStore(tmp_path / "w.db")
    today_dt = date(2026, 12, 31)
    n = 95
    days = [(today_dt - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]
    ones = np.full(n, 5.0)
    store.upsert_series(
        ZONE,
        DailyWeatherSeries(
            dates=days,
            precip_mm=ones,
            temp_2m_c=np.full(n, 10.0),
            soil_temp_c=np.full(n, 9.0),
            soil_moisture=np.full(n, 0.28),
            wind_kmh=np.full(n, 8.0),
            et0_mm=np.full(n, 1.5),
            ref_elevation_m=1371.0,
            source="aemet+open-meteo-live",
            temp_min_c=np.full(n, 3.0),
        ),
        today_iso=today_dt.isoformat(),
    )
    yest_iso = (today_dt - timedelta(days=1)).isoformat()
    start_iso = (today_dt - timedelta(days=35)).isoformat()
    shadow_start_iso = (today_dt - timedelta(days=shadow.HISTORY_DAYS)).isoformat()

    assert sync._check_backfill(store, ZONE, start_iso, yest_iso, True, shadow_start_iso) == (False, False)

    # Null out temp_min_c on day -60 (outside the 35d short window, inside the 90d shadow window)
    old_day = (today_dt - timedelta(days=60)).isoformat()
    with sqlite3.connect(tmp_path / "w.db") as conn:
        conn.execute("UPDATE daily_weather SET temp_min_c = NULL WHERE zone_id = ? AND date = ?", (ZONE, old_day))
    store._read_cache.clear()
    assert sync._check_backfill(store, ZONE, start_iso, yest_iso, True, shadow_start_iso) == (False, True)

    # Null out temp_min_c on day -10 (inside both windows)
    recent_day = (today_dt - timedelta(days=10)).isoformat()
    with sqlite3.connect(tmp_path / "w.db") as conn:
        conn.execute("UPDATE daily_weather SET temp_min_c = NULL WHERE zone_id = ? AND date = ?", (ZONE, recent_day))
    store._read_cache.clear()
    assert sync._check_backfill(store, ZONE, start_iso, yest_iso, True, shadow_start_iso) == (True, True)


def test_backfill_detects_missing_aemet_in_90d_shadow_window(tmp_path):
    """When a new zone was initially synced during an AEMET outage, it must auto-backfill 90d once AEMET returns."""
    import importlib.util
    from datetime import date, timedelta
    from boletus_madrid.model import shadow
    from boletus_madrid.weather.open_meteo import DailyWeatherSeries
    from boletus_madrid.weather.store import WeatherHistoryStore

    spec = importlib.util.spec_from_file_location("sync_ws_aemet", ROOT / "scripts" / "sync_weather_store.py")
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)

    store = WeatherHistoryStore(tmp_path / "w_aemet.db")
    today_dt = date(2026, 12, 31)
    n = 95
    days = [(today_dt - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]
    ones = np.full(n, 5.0)
    store.upsert_series(
        "cantalojas_galve",
        DailyWeatherSeries(
            dates=days,
            precip_mm=ones,
            temp_2m_c=np.full(n, 10.0),
            soil_temp_c=np.full(n, 9.0),
            soil_moisture=np.full(n, 0.28),
            wind_kmh=np.full(n, 8.0),
            et0_mm=np.full(n, 1.5),
            ref_elevation_m=1416.0,
            source="open-meteo-live+aifs+oro",
            temp_min_c=np.full(n, 3.0),
        ),
        today_iso=today_dt.isoformat(),
    )
    yest_iso = (today_dt - timedelta(days=1)).isoformat()
    start_iso = (today_dt - timedelta(days=35)).isoformat()
    shadow_start_iso = (today_dt - timedelta(days=shadow.HISTORY_DAYS)).isoformat()

    # With AEMET enabled: triggers 90d backfill automatically
    assert sync._check_backfill(store, "cantalojas_galve", start_iso, yest_iso, True, shadow_start_iso) == (True, True)
    # With AEMET disabled (or circuit breaker open): does not waste a 90d refetch
    assert sync._check_backfill(store, "cantalojas_galve", start_iso, yest_iso, False, shadow_start_iso) == (False, False)

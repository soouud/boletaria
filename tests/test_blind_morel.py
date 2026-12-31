"""The hidden morel rule: it cannot change unnoticed, never invents data and no screen uses it."""

from datetime import date, timedelta
import importlib.util
from pathlib import Path
import re

import numpy as np
import pytest

from boletus_madrid.config import load_regional_zones, load_species_profiles
from boletus_madrid.model import blind_morel as bm
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
from boletus_madrid.weather.store import WeatherHistoryStore

ROOT = Path(__file__).resolve().parents[1]
DAY = date(2027, 4, 15)


def series(end=DAY, n=40, rain=2.0, temp=9.0, drop=None):
    days = [(end - timedelta(days=n - 1 - i)).isoformat() for i in range(n) if i != drop]
    f = lambda v: np.full(len(days), float(v))  # noqa: E731
    return DailyWeatherSeries(dates=days, precip_mm=f(rain), temp_2m_c=f(temp), soil_temp_c=f(9), soil_moisture=f(0.25), wind_kmh=f(8),
                              et0_mm=f(2), ref_elevation_m=1371.0, source="aemet+open-meteo-live", temp_min_c=f(3))


def test_the_rule_is_the_one_that_was_frozen():
    assert bm.file_sha256() == bm.MODEL_SHA256, "Una regla congelada no se edita: crea una versión nueva"
    assert set(bm.load_rule()["zones"]) == set(load_regional_zones())  # the comarcas there were when it was frozen
    # Values worked out by hand from the published numbers: the code cannot change either
    out = bm.log_score(bm.load_rule(), [104, 104, 60, 150], [58, 0, 58, 58], [8.6, 8.6, 5, 14])
    assert out == pytest.approx(GOLDEN, abs=1e-3)


GOLDEN = [-0.285, -1.4428, -3.1162, -2.2141]


def test_a_modified_file_is_not_used(tmp_path):
    other = tmp_path / "m.json"
    other.write_bytes(bm.MODEL_PATH.read_bytes() + b" ")
    assert bm.load_rule(other) is None


def test_it_answers_in_every_zone_and_rain_helps():
    for zone in load_regional_zones():
        dry, wet = (bm.predict_zone(zone, series(rain=r), [DAY.isoformat()])[bm.SPECIES][0] for r in (0.0, 4.0))
        assert 0 <= dry["score"] < wet["score"] <= 1 and 0 <= dry["better_than_pct"] <= wet["better_than_pct"] <= 100


def test_gaps_and_other_seasons_get_no_answer():
    iso = DAY.isoformat()
    assert bm.predict_zone("guadarrama_lozoya", series(drop=20), [iso]) == {}
    assert bm.predict_zone("guadarrama_lozoya", series(n=20), [iso]) == {}
    assert bm.predict_zone("no_existe", series(), [iso]) == {}
    assert bm.predict_zone("burgos_pinares", series(), [iso]) == {}  # added later: it is not part of the test
    assert bm.predict_zone("guadarrama_lozoya", None, [iso]) == {}
    autumn = date(2027, 10, 20)
    assert bm.predict_zone("guadarrama_lozoya", series(end=autumn), [autumn.isoformat()]) == {}
    for edge in (date(2027, 2, 1), date(2028, 6, 15)):
        assert bm.predict_zone("guadarrama_lozoya", series(end=edge), [edge.isoformat()])


def _sync():
    spec = importlib.util.spec_from_file_location("sync_ws", ROOT / "scripts" / "sync_weather_store.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_daily_sync_logs_it_in_spring_only(tmp_path):
    sync, store = _sync(), WeatherHistoryStore(tmp_path / "w.db")
    zone = "guadarrama_lozoya"
    store.upsert_series(zone, series(end=DAY + timedelta(days=6), n=46), today_iso=DAY.isoformat())
    for _ in range(2):  # repeating the sync does not duplicate rows
        sync._record_blind_morel(store, [zone, "sierra_rincon"], DAY)
    rows = store.load_shadow_predictions(zone, model_id=bm.MODEL_ID)
    assert [r["target_date"] for r in rows] == [(DAY + timedelta(days=k)).isoformat() for k in range(7)]
    assert {r["species"] for r in rows} == {bm.SPECIES} and all(r["app_pct"] is None for r in rows)
    assert store.load_shadow_predictions("sierra_rincon", model_id=bm.MODEL_ID) == []
    sync._record_blind_morel(store, [zone], date(2027, 10, 20))
    assert len(store.load_shadow_predictions(zone, model_id=bm.MODEL_ID)) == 7


def test_the_daily_sync_skips_zones_added_after_freezing_without_false_warning(tmp_path, capsys):
    sync, store = _sync(), WeatherHistoryStore(tmp_path / "w.db")
    for z in ("guadarrama_lozoya", "cantalojas_galve", "burgos_pinares"):
        store.upsert_series(z, series(end=DAY + timedelta(days=6), n=46), today_iso=DAY.isoformat())
    sync._record_blind_morel(store, ["guadarrama_lozoya", "cantalojas_galve", "burgos_pinares", "sierra_rincon"], DAY)
    out = capsys.readouterr().out
    assert "cantalojas_galve" not in out and "burgos_pinares" not in out
    assert "Faltan días de tiempo en sierra_rincon." in out
    assert len(store.load_shadow_predictions("guadarrama_lozoya", model_id=bm.MODEL_ID)) == 7
    assert store.load_shadow_predictions("cantalojas_galve", model_id=bm.MODEL_ID) == []
    assert store.load_shadow_predictions("burgos_pinares", model_id=bm.MODEL_ID) == []


def test_no_screen_or_endpoint_uses_it():
    assert bm.SPECIES not in load_species_profiles()
    for folder in ("src/boletus_madrid/api", "src/boletus_madrid/recolector", "src/boletus_madrid/reports", "src/boletus_madrid/account", "web", "mobile/src"):
        for f in (ROOT / folder).rglob("*"):
            if f.suffix in {".py", ".js", ".html", ".ts", ".tsx"}:
                assert not re.search(r"blind_morel|colmenillas-blind", f.read_text(encoding="utf-8")), f

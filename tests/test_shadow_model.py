"""The frozen parallel model: it cannot change unnoticed, never invents data and is not shown anywhere."""

from datetime import date, timedelta
from pathlib import Path
import re

import numpy as np
import pytest

from boletus_madrid.config import load_zones_config
from boletus_madrid.model import shadow
from boletus_madrid.weather.open_meteo import DailyWeatherSeries
from boletus_madrid.weather.store import WeatherHistoryStore

ROOT = Path(__file__).resolve().parents[1]
END = date(2026, 10, 20)


def series(n=101, rain=2.0, temp=12.0, tmin=6.0, drop=None):
    days = [(END - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]
    keep = [i for i in range(n) if i != drop]
    f = lambda v: np.full(len(keep), float(v))  # noqa: E731
    return DailyWeatherSeries(
        dates=[days[i] for i in keep], precip_mm=f(rain), temp_2m_c=f(temp), soil_temp_c=f(10), soil_moisture=f(0.25), wind_kmh=f(8),
        et0_mm=f(2), ref_elevation_m=1159.0, source="aemet+open-meteo-live", temp_min_c=f(tmin))


def test_the_file_is_the_one_that_was_frozen():
    assert shadow.file_sha256() == shadow.MODEL_SHA256, "Un modelo congelado no se edita: crea una versión nueva"
    m = shadow.load_model()
    assert str(m["model_id"]) == shadow.MODEL_ID and tuple(m["features"]) == shadow.FEATURES and tuple(m["species"]) == shadow.SPECIES


def test_a_modified_file_is_not_used(tmp_path):
    other = tmp_path / "m.npz"
    other.write_bytes(shadow.MODEL_PATH.read_bytes() + b"x")
    assert shadow.load_model(other) is None


def test_its_normal_weather_was_made_with_the_stations_the_app_uses():
    m = shadow.load_model()
    now = {z: ",".join(s["idema"] for s in cfg.stations) for z, cfg in load_zones_config().items()}
    assert dict(zip(m["zones"].tolist(), m["stations"].tolist())) == now, "Si cambian las estaciones hay que congelar otra versión"


def test_every_zone_and_species_gets_a_sensible_answer():
    for zid in load_zones_config():
        out = shadow.predict_zone(zid, series(), [END.isoformat()])
        assert set(out) == set(shadow.SPECIES)
        for rows in out.values():
            assert np.isfinite(rows[0]["score"]) and 0 <= rows[0]["better_than_pct"] <= 100


def test_a_dry_autumn_is_worse_than_a_wet_one():
    day = END.isoformat()
    dry = shadow.predict_zone("guadarrama_lozoya", series(rain=0.0), [day])
    wet = shadow.predict_zone("guadarrama_lozoya", series(rain=4.0), [day])
    for sp in shadow.SPECIES:
        assert wet[sp][0]["score"] > dry[sp][0]["score"], sp


def test_a_missing_day_gives_no_answer_instead_of_a_drought():
    assert shadow.predict_zone("guadarrama_lozoya", series(drop=60), [END.isoformat()]) == {}
    assert shadow.predict_zone("guadarrama_lozoya", series(n=60), [END.isoformat()]) == {}
    assert shadow.predict_zone("no_existe", series(), [END.isoformat()]) == {}


def test_it_is_logged_next_to_what_the_app_showed(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w.db")
    day = END.isoformat()
    store.upsert_calendar_forecasts("z", "edulis", day, [{"date": day, "suitability_pct": 61.0}])
    row = {"date": day, "score": 0.5, "better_than_pct": 80.0}
    for _ in range(2):  # repeating the sync does not duplicate rows
        assert store.upsert_shadow_predictions("m1", "z", day, {"edulis": [row], "aereus": [row]}) == 2
    with store._connect() as conn:
        rows = conn.execute("SELECT species, better_than_pct, app_pct FROM shadow_predictions ORDER BY species").fetchall()
    assert [tuple(r) for r in rows] == [("aereus", 80.0, None), ("edulis", 80.0, 61.0)]


@pytest.mark.parametrize("folder", ["src/boletus_madrid/api", "src/boletus_madrid/recolector", "src/boletus_madrid/reports", "src/boletus_madrid/account", "web", "mobile/src"])
def test_no_screen_or_endpoint_uses_it(folder):
    for f in (ROOT / folder).rglob("*"):
        if f.suffix in {".py", ".js", ".html", ".ts", ".tsx"}:
            assert not re.search(r"shadow_predictions|model\.shadow|model import shadow|boletaculo-shadow", f.read_text(encoding="utf-8")), f

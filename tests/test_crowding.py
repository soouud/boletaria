"""Expected crowd: an estimate shown next to the score, never inside it."""

from datetime import date
import json

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.model import crowding
from boletus_madrid.model.engine import MultiZoneEngine

SATURDAY, TUESDAY = "2026-10-17", "2026-10-20"


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


def _point(engine, lon, lat, day, zone="guadarrama_lozoya"):
    return engine.inspect_point(lon=lon, lat=lat, species="edulis", target_date=day, scenario="climatology_10y", zone_id=zone)


@pytest.mark.parametrize("day, zone, off", [
    ("2026-10-17", "", True), ("2026-10-20", "", False), ("2026-10-12", "", True), ("2026-12-07", "", True),  # puente
    ("2027-03-26", "", True),  # Good Friday
    ("2026-04-23", "soria_urbion", True), ("2026-04-23", "guadarrama_lozoya", False), ("2026-05-02", "avila_gredos", True),
])
def test_calendar(day, zone, off):
    assert crowding.is_non_working(date.fromisoformat(day), zone) is off


def test_level_follows_distance_day_and_season():
    def level(minutes, day, rain=None):
        return crowding.describe_point(minutes, day, rain_mm=rain)["level"]
    assert [level(m, SATURDAY) for m in (2, 25, 90)] == ["alta", "media", "baja"]
    assert [level(m, TUESDAY) for m in (2, 40)] == ["media", "baja"]
    assert level(2, "2026-02-14") == "media" and level(20, "2026-02-14") == "baja"
    assert level(10, SATURDAY) == "alta" and level(10, SATURDAY, rain=20) == "media" and level(10, SATURDAY, rain=1) == "alta"


def test_conclusions_hold_for_both_measured_weekend_factors():
    """Fungi recorders say 1.9 and the Park counters 2.95: roadside and remote spots must not depend on the choice."""
    for factor in (1.9, 2.95):
        assert list(crowding.level_grid(np.array([3.0, 60.0]), factor)) == [2, 0]


def test_constants_match_the_study():
    study = json.loads((DATA_DIR / "validation" / "crowding_study.json").read_text(encoding="utf-8"))
    d, c = study["distancia"], study["calendario_septiembre_a_diciembre"]
    assert d["escala_ic95"][0] <= crowding.WALK_SCALE_MIN <= d["escala_ic95"][1]
    assert d["suelo_ic95"][0] <= crowding.WALK_FLOOR <= d["suelo_ic95"][1]
    assert c["dia_con_5_mm_o_mas"]["ic95"][0] <= crowding.WET_DAY_FACTOR <= c["dia_con_5_mm_o_mas"]["ic95"][1]
    park = study["contadores_parque_nacional_2025"]["no_laborable_frente_a_laborable"]["octubre"]
    assert c["no_laborable_frente_a_laborable"]["factor"] < crowding.NON_WORKING_FACTOR < park
    for m, v in c["por_mes_octubre_noviembre_es_1"].items():
        assert crowding.MONTH_FACTOR[int(m)] == pytest.approx(v, abs=0.02)


def test_every_comarca_has_real_access(engine):
    for zone in load_zones_config():
        walk = engine.engines[zone].static["walk_min"]
        assert (walk < 3).any() and np.median(walk) < 60, zone


def test_shoreline_forest_is_not_trapped_at_255(engine):
    """Reservoir water masks must not trap forested shoreline pixels right next to roads at 255."""
    from scipy.ndimage import minimum_filter

    for zone in load_zones_config():
        st = engine.engines[zone].static
        walk = st["walk_min"]
        forest = st["host_id"] > 0.5
        trapped_near_road = (walk >= 254.5) & forest & (minimum_filter(walk, size=5) < 30.0)
        assert not np.any(trapped_near_road), (zone, int(trapped_near_road.sum()))


def test_morcuera_pass_on_a_saturday(engine):
    # On the M-611: busy on an October Saturday, less so on a Tuesday
    lon, lat = -3.8385, 40.8300
    sat, tue = _point(engine, lon, lat, SATURDAY), _point(engine, lon, lat, TUESDAY)
    assert sat["crowd"]["level"] == "alta" and tue["crowd"]["level"] != "alta" and sat["crowd"]["estimate"]


def test_score_does_not_depend_on_the_crowd(engine, monkeypatch):
    lon, lat = -3.8385, 40.8300
    before = _point(engine, lon, lat, SATURDAY)["scores"]
    static = engine.engines["guadarrama_lozoya"].static
    monkeypatch.setitem(static, "walk_min", np.full_like(static["walk_min"], 200.0))
    after = _point(engine, lon, lat, SATURDAY)
    assert after["crowd"]["level"] == "baja" and after["scores"] == before


def test_closed_and_burnt_places_say_nothing_about_crowds(engine):
    assert "crowd" not in _point(engine, -3.5026, 41.1186, SATURDAY, "sierra_rincon")
    assert "crowd" not in _point(engine, -4.60, 40.38, SATURDAY, "avila_gredos")


def test_typical_weather_is_not_a_rain_forecast(engine):
    eng = engine.engines["guadarrama_lozoya"]
    assert crowding.known_rain(eng._get_weather_for_date(SATURDAY, scenario="climatology_10y")) is None
    assert crowding.known_rain(eng._get_weather_for_date(SATURDAY, scenario="autumn_bloom")) is None


def test_report_uses_the_same_estimate(engine, tmp_path):
    from boletus_madrid.api.server import create_app

    client = create_app(engine=engine, account_path=tmp_path / "account.json").test_client()
    points = [{"lon": -3.8385, "lat": 40.8300}, {"lon": -3.5026, "lat": 41.1186}, {"lon": -2.848, "lat": 41.93}]
    data = client.post("/api/audit-report?format=json", json={"species": "edulis", "month": 10, "points": points}).get_json()["points"]
    assert (data[0]["access"]["crowd_weekend"], data[0]["access"]["crowd_weekday"]) == ("alta", "media")
    assert data[1]["access"]["crowd_weekend"] == "no procede"  # Hayedo de Montejo
    assert data[2]["access"]["walk_min"] < 120  # it used to measure the distance to Montejo, over 85 km away

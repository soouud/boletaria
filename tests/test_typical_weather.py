"""What is usual on a date: real years run one by one, without steps between months."""

from datetime import date, timedelta
import json

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.weather.open_meteo import build_monthly_climatology_series, soil_offset_c

SCENARIO = "climatology_10y"


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


def _wood_score(eng, day, scenario=SCENARIO):
    return eng.evaluate("edulis", day, scenario)["final_suitability"][eng.static["host_id"] > 0.5]


def test_archive_ships_with_the_code_for_every_comarca(engine):
    for zone in load_zones_config():
        archive = engine.engines[zone]._load_10y_archive()
        assert archive["wind"] == "mean" and len(archive["records"]) > 3650, zone
        assert len(engine.engines[zone]._typical_years("2027-01-10", SCENARIO)) == 10, zone


@pytest.mark.parametrize("around", ["2026-10-01", "2026-11-01", "2027-03-01", "2026-09-27"])
def test_nothing_jumps_when_the_month_changes(engine, around):
    """The mean score of Lozoya used to go from 36 % to 80 % overnight on 1 October."""
    eng = engine.engines["guadarrama_lozoya"]
    day = date.fromisoformat(around)
    before, after = (_wood_score(eng, d.isoformat()) for d in (day - timedelta(days=1), day))
    assert abs(after.mean() - before.mean()) < 0.03
    assert np.abs(after - before).max() < 0.08


def test_monthly_fallback_does_not_jump_either():
    a, b = (build_monthly_climatology_series(month=int(d[5:7]), target_date=d) for d in ("2026-09-30", "2026-10-01"))
    assert abs(a.soil_temp_c[-1] - b.soil_temp_c[-1]) < 0.4 and abs(a.precip_mm.sum() - b.precip_mm.sum()) < 3
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(365)]
    assert max(abs(soil_offset_c(x) - soil_offset_c(y)) for x, y in zip(days, days[1:])) <= 0.021


def test_average_of_years_is_not_a_perfect_autumn(engine):
    """Averaging the weather first scored 99.9 % on every day of October."""
    scores = [float(_wood_score(engine.engines["guadarrama_lozoya"], f"2026-10-{d:02d}").max()) for d in (1, 11, 21, 31)]
    assert max(scores) < 0.95 and max(scores) - min(scores) > 0.05


def test_season_has_the_right_shape(engine):
    eng = engine.engines["guadarrama_lozoya"]
    autumn, winter, summer = (float(_wood_score(eng, d).mean()) for d in ("2026-10-30", "2027-01-20", "2026-07-20"))
    assert autumn > 0.4 and winter < 0.1 and summer < autumn / 2


def test_says_in_how_many_years(engine):
    def look(day, live=False):
        return engine.inspect_point(lon=-3.8515, lat=40.848, species="edulis", target_date=day, scenario=SCENARIO, zone_id="guadarrama_lozoya")
    october, january = look("2027-10-30"), look("2027-01-20")
    assert october["scores"]["n_years"] == 10 and october["scores"]["good_years"] >= 4 and january["scores"]["good_years"] == 0
    assert "ERA5" in october["weather_source_label"] and "AEMET" not in october["weather_source_label"]
    simulated = engine.inspect_point(lon=-3.8515, lat=40.848, species="edulis", target_date="2027-10-30", scenario="autumn_bloom", zone_id="guadarrama_lozoya")
    assert "n_years" not in simulated["scores"]


def test_study_is_honest_about_what_improved():
    study = json.loads((DATA_DIR / "validation" / "typical_season_study.json").read_text(encoding="utf-8"))
    low, high = study["ahora_frente_a_antes"]["ic95_diferencia"]
    assert low < 0 < high  # no better at guessing the season: what changes is the meaning of the number
    assert study["dias_por_encima_de_0_9_pct"]["ahora"] < study["dias_por_encima_de_0_9_pct"]["antes"]


def test_typical_cache_is_compact_and_bounded(engine):
    eng = engine.engines["guadarrama_lozoya"]
    for day in ("2026-09-15", "2026-10-15", "2026-11-15", "2026-12-15", "2027-01-15"):
        eng.evaluate("edulis", day, SCENARIO)
    assert len(eng._typical_cache) <= 10
    m, d, each = next(iter(eng._typical_cache.values()))
    assert each.dtype == np.uint8
    assert all(v.dtype == np.float16 for v in m.values())
    assert all(v.dtype == np.float16 for v in d.values())


def test_calendar_api_historical_series_and_bands_vary_by_year_window(engine, tmp_path):
    from boletus_madrid.account.store import AccountStore
    from boletus_madrid.api.server import create_app
    from boletus_madrid.config import load_pilot_config
    from boletus_madrid.model.engine import BoletusEngine

    # 1) Single-zone BoletusEngine with zone_id=None still resolves shipped climate archive
    cfg = load_pilot_config()
    cfg.zone_id = None
    assert BoletusEngine(cfg=cfg)._load_10y_archive() is not None

    # 2) /api/account/calendar returns genuinely distinct 2y, 5y, and 10y series AND band widths
    acc = AccountStore(tmp_path / "user_account.json")
    app = create_app(engine=engine, account_store=acc)
    client = app.test_client()

    for year, month in ((2026, 10), (2026, 12)):
        resp = client.get(
            f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={year}&month={month}&live=false"
        )
        assert resp.status_code == 200
        payload = resp.get_json()
        meta = payload["historical_windows_meta"]
        assert meta["n_years_total"] == 10
        assert meta["default_window"] == 10
        assert meta["year_ranges"] == {"2y": "2024–2025", "5y": "2021–2025", "10y": "2016–2025"}
        # Calendar cells (suitability_pct) and default chart series (10y) must match on every historical day
        for d in payload["days"]:
            assert d["suitability_pct"] == d["historical_by_window"]["10y"]["pct"]

        series_by_win = {w: [d["historical_by_window"][w]["pct"] for d in payload["days"]] for w in ("2y", "5y", "10y")}
        spread_by_win = {w: [d["historical_by_window"][w]["spread"] for d in payload["days"]] for w in ("2y", "5y", "10y")}
        assert series_by_win["2y"] != series_by_win["5y"]
        assert series_by_win["5y"] != series_by_win["10y"]
        assert series_by_win["2y"] != series_by_win["10y"]
        assert spread_by_win["2y"] != spread_by_win["5y"]
        assert spread_by_win["5y"] != spread_by_win["10y"]
        assert spread_by_win["2y"] != spread_by_win["10y"]

    # 3) Studio climatology_2y / 5y / 10y return distinct suitability scores & n_years
    ze = engine.engines["guadarrama_lozoya"]
    studio_vals = {}
    for w, sc in ((2, "climatology_2y"), (5, "climatology_5y"), (10, "climatology_10y")):
        ev = ze.evaluate("edulis", "2026-10-18", sc)
        assert int(ev["n_years"]) == w
        studio_vals[w] = round(float(ev["final_suitability"].mean()) * 100.0, 2)
    assert len(set(studio_vals.values())) == 3

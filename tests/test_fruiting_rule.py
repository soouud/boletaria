"""Season x rain x temperature rule of níscalo and seta de cardo."""

from dataclasses import replace
from datetime import date, timedelta

import numpy as np

from boletus_madrid.config import load_species_profiles
from boletus_madrid.model.engine import PRIOR_RAIN_DAYS, BoletusEngine, MultiZoneEngine
from boletus_madrid.model.suitability import compute_dynamic_fruiting, season_curve
from boletus_madrid.weather.downscale import _rain_sum, downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries

PROFILES = load_species_profiles()
SITE = {
    k: np.array([v], dtype=np.float32)
    for k, v in dict(dem=1000.0, twi=6.8, fcc_pct=50.0, wind_exposure=0.4, soil_sand_pct=60.0, solar_mid_autumn=3.0).items()
}


def _weather(rain_day=3.0, temp=11.0, prior=None, days=29):
    first = date(2026, 11, 20) - timedelta(days=days - 1)
    flat = lambda v: np.full(days, float(v))  # noqa: E731
    return DailyWeatherSeries(
        dates=[(first + timedelta(days=i)).isoformat() for i in range(days)], precip_mm=flat(rain_day), temp_2m_c=flat(temp),
        soil_temp_c=flat(temp), soil_moisture=flat(0.3), wind_kmh=flat(5), et0_mm=flat(1), ref_elevation_m=1000.0,
        prior_precip_mm=prior,
    )


def _score(species, weather, doy=324):
    micro = downscale_microclimate(SITE, weather, profile=PROFILES[species])
    return float(compute_dynamic_fruiting(np.ones(1, dtype=np.float32), micro, PROFILES[species], doy=doy)["dynamic_fruiting"][0])


def test_more_rain_never_lowers_the_score():
    for species in ("niscalo", "cardo"):
        scores = [_score(species, _weather(rain_day=r)) for r in (0, 0.5, 1, 2, 4, 8, 16)]
        assert scores == sorted(scores)
        assert scores[0] == 0.0 and scores[-1] >= 0.99
    # At exact seasonal peak with ample rain, both reach 1.0
    assert _score("niscalo", _weather(rain_day=16), doy=327) == 1.0
    assert _score("cardo", _weather(rain_day=16), doy=330) == 1.0


def test_rain_cap_and_acute_freeze_wind_guards():
    # 1. Heavy rain (> rain_full_mm) is capped at 1.0 and cannot override freezing temperatures or off-season
    micro_wet_freeze = {
        "rule_rain_mm": np.array([250.0], dtype=np.float32),
        "rule_temp_c": np.array([0.0], dtype=np.float32),
    }
    res_cardo_freeze = compute_dynamic_fruiting(
        np.ones(1, dtype=np.float32), micro_wet_freeze, PROFILES["cardo"], doy=330
    )
    assert float(res_cardo_freeze["api_score"][0]) == 1.0
    assert float(res_cardo_freeze["dynamic_fruiting"][0]) < 0.02

    micro_jan_wet = {
        "rule_rain_mm": np.array([150.0], dtype=np.float32),
        "rule_temp_c": np.array([4.0], dtype=np.float32),
    }
    res_cardo_jan = compute_dynamic_fruiting(
        np.ones(1, dtype=np.float32), micro_jan_wet, PROFILES["cardo"], doy=20
    )
    assert float(res_cardo_jan["dynamic_fruiting"][0]) < 0.16

    # 2. Acute frozen ground (t_soil_min_5d < 0 C) strongly dampens niscalo and cardo even after mild 20d air avg
    mild_w = _weather(rain_day=6.0, temp=11.0)
    mild_micro = downscale_microclimate(SITE, mild_w, profile=PROFILES["niscalo"])
    frozen_micro = dict(mild_micro, soil_temp_min_5d_c=np.array([-1.0], dtype=np.float32))
    for sp in ("niscalo", "cardo"):
        s_mild = float(compute_dynamic_fruiting(np.ones(1, dtype=np.float32), mild_micro, PROFILES[sp], doy=327)["dynamic_fruiting"][0])
        s_froz = float(compute_dynamic_fruiting(np.ones(1, dtype=np.float32), frozen_micro, PROFILES[sp], doy=327)["dynamic_fruiting"][0])
        assert s_mild > 0.90
        assert s_froz == 0.0

    # 3. Severe desiccating wind (> 25 km/h) dampens fruiting while mild wind (<= 25 km/h) is neutral
    mild_wind_micro = dict(mild_micro, effective_wind_kmh=np.array([15.0], dtype=np.float32))
    gale_micro = dict(mild_micro, effective_wind_kmh=np.array([40.0], dtype=np.float32))
    s_calm = float(compute_dynamic_fruiting(np.ones(1, dtype=np.float32), mild_wind_micro, PROFILES["niscalo"], doy=327)["dynamic_fruiting"][0])
    s_gale = float(compute_dynamic_fruiting(np.ones(1, dtype=np.float32), gale_micro, PROFILES["niscalo"], doy=327)["dynamic_fruiting"][0])
    assert s_calm > 0.90
    assert s_gale < 0.5 * s_calm


def test_season_and_temperature():
    assert _score("niscalo", _weather(), doy=320) > _score("niscalo", _weather(), doy=275) > _score("niscalo", _weather(), doy=200)
    assert _score("niscalo", _weather(), doy=110) == 0.0  # no spring season
    assert _score("cardo", _weather(), doy=320) > _score("cardo", _weather(), doy=120) > 0.3
    assert _score("niscalo", _weather(temp=11)) > _score("niscalo", _weather(temp=2))
    assert _score("niscalo", _weather(temp=11)) > _score("niscalo", _weather(temp=22))
    assert season_curve(None, [[327, 40, 29, 1.0]]) == 1.0
    assert abs(season_curve(366, [[10, 30, 30, 1.0]]) - season_curve(20, [[10, 30, 30, 1.0]])) < 0.02  # the year wraps


def test_niscalo_reads_the_rain_before_the_window():
    wet, dry = _weather(prior=np.full(PRIOR_RAIN_DAYS, 6.0)), _weather(prior=np.zeros(PRIOR_RAIN_DAYS))
    assert _rain_sum(wet, 45) == 29 * 3 + 16 * 6
    assert _rain_sum(_weather(), 45) == 45 * 3  # unknown days count as average, not as dry
    assert _score("niscalo", wet) > _score("niscalo", dry)
    assert _score("cardo", wet) == _score("cardo", dry)  # its memory fits in the window


def test_slicing_keeps_the_rain_that_falls_out_of_the_window():
    long = replace(_weather(days=39), precip_mm=np.arange(39.0), prior_precip_mm=np.full(16, 100.0))
    cut = BoletusEngine._slice_weather_window(long, 38)
    assert len(cut.dates) == 29 and cut.prior_precip_mm.tolist() == [100.0] * 6 + [float(i) for i in range(10)]


def test_stored_rain_completes_a_live_window(monkeypatch):
    eng = MultiZoneEngine().engines["guadarrama_lozoya"]
    series = _weather()
    asked = []

    def rows(_zone, start, end):
        asked.append((start, end))
        first = date.fromisoformat(start)
        return {(first + timedelta(days=i)).isoformat(): {"precip_mm": 2.0} for i in range(16)}

    monkeypatch.setattr(eng._weather_store, "load_rows", rows)
    full = eng._with_prior_rain(series)
    assert asked == [("2026-10-07", "2026-10-22")] and series.dates[0] == "2026-10-23"
    assert full.prior_precip_mm.tolist() == [2.0] * 16 and series.prior_precip_mm is None
    monkeypatch.setattr(eng._weather_store, "load_rows", lambda *a: {})
    assert eng._with_prior_rain(series).prior_precip_mm is None


def test_inspector_explains_the_rule_and_boletus_keeps_its_factors():
    eng = MultiZoneEngine()
    keys = lambda sp: set(eng.inspect_point(-3.857, 40.834, species=sp, target_date="2026-11-10")["scores"]["breakdown_pct"])  # noqa: E731
    assert {"Lluvia de las últimas semanas", "Temperatura de las últimas semanas", "Estacionalidad"} <= keys("niscalo")
    assert "Humedad edáfica" not in keys("niscalo")
    assert "Humedad edáfica" in keys("edulis") and "Lluvia de las últimas semanas" not in keys("edulis")


def test_boletus_have_a_season():
    eng = MultiZoneEngine().engines["guadarrama_lozoya"]

    def best(species, day):
        return float(np.percentile(eng.evaluate(species, day, scenario="climatology_10y")["final_suitability"], 99))

    # No citation of B. edulis in central Spain falls in May, and May used to beat October
    # …but a stray one can turn up, so it is rare rather than impossible
    assert 0.0 < best("edulis", "2026-05-15") <= 0.1 and best("edulis", "2026-02-15") <= 0.1
    assert best("edulis", "2026-10-15") > 0.4
    assert best("pinophilus", "2026-05-25") > 0.3 and best("reticulatus", "2026-06-05") > 0.3
    assert best("edulis", "2026-12-29") <= 0.1


def test_the_calendar_says_when_a_species_is_out_of_season(tmp_path):
    from boletus_madrid.api.server import create_app

    client = create_app(account_path=tmp_path / "account.json").test_client()

    def off(species, month):
        r = client.get(f"/api/account/calendar?zone=guadarrama_lozoya&species={species}&year=2027&month={month}")
        return {d["off_season"] for d in r.get_json()["days"]}

    assert off("edulis", 2) == {True} and off("edulis", 10) == {False}
    assert off("niscalo", 6) == {True} and off("niscalo", 11) == {False}
    assert off("cardo", 7) == {True} and off("cardo", 5) == {False}

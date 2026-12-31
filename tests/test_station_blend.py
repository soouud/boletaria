"""Each zone reads several AEMET stations and mixes them at the reference altitude."""

from types import SimpleNamespace

import pytest

from boletus_madrid.config import load_zones_config
from boletus_madrid.weather import aemet
from boletus_madrid.weather.open_meteo import load_orographic_calibration

NEAR = {"idema": "A", "lat": 40.0, "lon": -4.0, "elev_m": 1000.0}
FAR = {"idema": "B", "lat": 40.2, "lon": -4.0, "elev_m": 1000.0}
HIGH = {"idema": "C", "lat": 40.0, "lon": -4.0, "elev_m": 1500.0}
DAY = "2026-10-10"


def _blend(days, *stations):
    return aemet.blend_station_days(days, list(stations), lat=40.0, lon=-4.0, ref_elev_m=1000.0)


def test_the_nearest_station_weighs_most():
    out = _blend({"A": {DAY: {"precip_mm": 10.0}}, "B": {DAY: {"precip_mm": 0.0}}}, NEAR, FAR)
    assert 9.0 < out[DAY]["precip_mm"] < 10.0


def test_a_gap_is_neither_a_zero_nor_a_lost_day():
    days = {"A": {DAY: {"temp_2m_c": 8.0}}, "B": {DAY: {"precip_mm": 12.0}, "2026-10-11": {"precip_mm": 3.0}}}
    out = _blend(days, NEAR, FAR)
    share = out[DAY].pop("station_share")  # the far station, the only one with rain, is a small part of the network
    assert 0.01 < share < 0.1 and out["2026-10-11"].pop("station_share") == share
    assert out[DAY] == {"temp_2m_c": pytest.approx(8.0), "precip_mm": pytest.approx(12.0)}
    assert out["2026-10-11"] == {"precip_mm": pytest.approx(3.0)}


def test_temperature_is_moved_to_the_reference_altitude_and_rain_is_not():
    out = _blend({"C": {DAY: {"temp_2m_c": 5.0, "temp_min_c": 1.0, "precip_mm": 7.0}}}, HIGH)[DAY]
    assert out.pop("station_share") == 1.0
    assert out == {"temp_2m_c": pytest.approx(8.0), "temp_min_c": pytest.approx(3.0), "precip_mm": pytest.approx(7.0)}


def test_a_station_that_fails_does_not_take_the_others_down():
    zone = SimpleNamespace(
        ref_station=NEAR, stations=[NEAR, FAR], bbox_wgs84=SimpleNamespace(min_lat=39.9, max_lat=40.1, min_lon=-4.1, max_lon=-3.9)
    )

    def fetch(idema, target, **kwargs):
        if idema == "A":
            raise RuntimeError("429")
        return {DAY: {"precip_mm": 4.0}}

    assert aemet.fetch_zone_station_days(zone, DAY, fetch=fetch)[DAY]["precip_mm"] == pytest.approx(4.0)


def test_a_zone_without_a_list_keeps_its_single_station():
    zone = SimpleNamespace(ref_station=NEAR, stations=[])
    assert aemet.fetch_zone_station_days(zone, DAY, fetch=lambda i, t: {DAY: {"precip_mm": 1.0}}) == {DAY: {"precip_mm": 1.0}}


def test_every_zone_has_several_stations_and_its_reference_among_them():
    cal = load_orographic_calibration()
    for zid, zone in load_zones_config().items():
        ids = [s["idema"] for s in zone.stations]
        assert 4 <= len(ids) == len(set(ids)) <= 6, zid
        assert zone.ref_station["idema"] in ids, zid
        assert 0.6 <= cal[zid]["rain_mult"] <= 1.55 and -2.2 <= cal[zid]["tmin_offset_c"] <= 1.4, zid

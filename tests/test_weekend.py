"""«¿Dónde voy este fin de semana?»: which weekend, which order, and what it must not reveal."""

from datetime import date, timedelta
import json
from pathlib import Path

import numpy as np
import pytest

from boletus_madrid.api.server import create_app
from boletus_madrid.model import weekend as wk
from boletus_madrid.model.engine import MultiZoneEngine


@pytest.mark.parametrize("today, expected, title", [
    (date(2026, 11, 11), ["2026-11-14", "2026-11-15"], "Sábado 14 y domingo 15 de noviembre"),
    (date(2026, 11, 14), ["2026-11-14", "2026-11-15"], "Sábado 14 y domingo 15 de noviembre"),
    (date(2026, 11, 15), ["2026-11-15"], "Domingo 15 de noviembre"),
    (date(2026, 10, 30), ["2026-10-31", "2026-11-01"], "Sábado 31 de octubre y domingo 1 de noviembre"),
])
def test_which_weekend(today, expected, title):
    days = wk.weekend_days(today)
    assert [d.isoformat() for d in days] == expected and wk.title_text(days) == title


@pytest.fixture(scope="module")
def november():
    """A November without forecast: the engine answers with what is usual."""
    engines = MultiZoneEngine().engines
    with pytest.MonkeyPatch.context() as mp:
        for eng in engines.values():
            def usual(species, target_date, use_live_weather=False, base_date=None, _eval=eng.evaluate, **kw):
                return _eval(species=species, target_date=target_date, **kw)
            mp.setattr(eng, "evaluate", usual)
            mp.setattr(eng, "_get_weather_for_date", lambda *a, _w=eng.get_weather, **k: _w("2026-11-14", scenario="climatology"))
        yield wk.build_weekend({k: engines[k] for k in ("guadarrama_lozoya", "sierra_oeste", "soria_urbion")}, date(2026, 11, 11))


def test_order_words_and_permits(november):
    assert november["in_season"] and not november["from_forecast"]
    order = [k for _, k, _ in wk.LEVELS] + ["fuera"]
    ranks = [order.index(z["level"]) for z in november["zones"]]
    assert ranks == sorted(ranks) and len(ranks) == 3
    by_id = {z["zone_id"]: z for z in november["zones"]}
    assert by_id["soria_urbion"]["access"].startswith("Necesitas permiso.")
    assert "finca privada" in by_id["sierra_oeste"]["access"] and "ardido" in by_id["sierra_oeste"]["warnings"][0]
    assert all(z["compared"] == "" for z in november["zones"])  # nothing to compare without a forecast


def test_no_percentages_are_sent(november):
    text = json.dumps(november, ensure_ascii=False)
    assert "_pct" not in text and "suitability" not in text
    assert "%" not in "".join(z["level_label"] + z["compared"] + z["access"] for z in november["zones"])


def _fake_zone(scores):
    class Zone:
        profiles = {k: {"scientific_name": k, "common_name": k, "group": "boletus", "season_windows": [[1, 366]],
                        "validation_stage": "modelo_ecologico" if k == "nueva" else "ok"} for k in scores}
        grid = type("G", (), {"height": 30, "width": 30, "resolution_m": 50.0, "rowcol_to_xy": staticmethod(lambda r, c: (r * 0 + 440000.0, c * 0 + 4520000.0))})()
        cfg = type("C", (), {"short_name": "Prueba"})()
        static = {"host_id": np.ones((30, 30))}

        def evaluate(self, species, target_date, **_):
            v = np.full((30, 30), scores[species] / 100.0)
            return {"final_suitability": v, "static_habitat": np.ones((30, 30))}

        def legal_grid(self, _, weekly=True):
            return np.full((30, 30), 2)

        def closed_day(self, _):
            return None

        def legal_info(self, *_a, **_k):
            return {"zone_id": 2}

        def _get_weather_for_date(self, *_a, **_k):
            return type("W", (), {"source": "aemet+open-meteo-live"})()

    return Zone()


def test_a_species_on_trial_does_not_lead_within_the_same_level():
    days, today = [date(2026, 11, 14)], date(2026, 11, 12)
    z = wk.zone_weekend("x", _fake_zone({"nueva": 95, "edulis": 75}), days, today)
    assert z["species"] == "edulis" and z["others"] == ["nueva"] and not z["trial"]
    z = wk.zone_weekend("x", _fake_zone({"nueva": 75, "edulis": 55}), days, today)
    assert z["species"] == "nueva" and z["trial"]


def test_out_of_season_says_what_comes_next():
    zone = _fake_zone({"edulis": 90})
    zone.profiles["edulis"]["season_windows"] = [[166, 334]]
    out = wk.build_weekend({"x": zone}, date(2027, 2, 16))
    assert not out["in_season"] and out["zones"][0]["level"] == "fuera"
    assert out["next_season"] == {"species_name": "edulis", "month": "junio"}


def test_page_and_api_compute_once(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("boletus_madrid.api.server.build_weekend", lambda *_: calls.append(1) or {"zones": []})
    client = create_app(account_path=tmp_path / "account.json").test_client()
    assert "¿Dónde voy este fin de semana?" in client.get("/finde").get_data(as_text=True)
    assert client.get("/api/weekend").status_code == client.get("/api/weekend").status_code == 200
    assert len(calls) == 1
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", "1")
    assert client.get("/api/weekend").status_code == 401  # the closed beta stays closed


def test_climatology_10y_skipped_when_not_from_forecast():
    seen_scenarios = []

    class TrackingZone:
        profiles = {"edulis": {"scientific_name": "Boletus edulis", "common_name": "edulis", "group": "boletus",
                               "season_windows": [[1, 366]], "validation_stage": "ok"}}
        grid = type("G", (), {"height": 30, "width": 30, "resolution_m": 50.0,
                              "rowcol_to_xy": staticmethod(lambda r, c: (r * 0 + 440000.0, c * 0 + 4520000.0))})()
        cfg = type("C", (), {"short_name": "Track"})()
        static = {"host_id": np.ones((30, 30))}

        def __init__(self, source):
            self._source = source

        def evaluate(self, species, target_date, scenario="climatology", **_):
            seen_scenarios.append(scenario)
            v = np.full((30, 30), 0.75)
            return {"final_suitability": v, "static_habitat": np.ones((30, 30))}

        def legal_grid(self, _, weekly=True):
            return np.full((30, 30), 2)

        def closed_day(self, _):
            return None

        def legal_info(self, *_a, **_k):
            return {"zone_id": 2}

        def _get_weather_for_date(self, *_a, **_k):
            return type("W", (), {"source": self._source})()

    days, today = [date(2026, 11, 14)], date(2026, 11, 12)
    z_clim = wk.zone_weekend("clim", TrackingZone("climatology-10y"), days, today)
    assert z_clim["compared"] == "" and "climatology_10y" not in seen_scenarios

    seen_scenarios.clear()
    z_live = wk.zone_weekend("live", TrackingZone("aemet+open-meteo-live"), days, today)
    assert "climatology_10y" in seen_scenarios and z_live["compared"] != ""


def test_parallel_build_weekend_is_deterministic():
    engines = {
        "z_low": _fake_zone({"edulis": 40}),
        "z_tie_b": _fake_zone({"edulis": 75}),
        "z_tie_a": _fake_zone({"edulis": 75}),
        "z_top": _fake_zone({"edulis": 90}),
    }
    first = wk.build_weekend(engines, date(2026, 11, 11))
    second = wk.build_weekend(engines, date(2026, 11, 11))
    assert [z["zone_id"] for z in first["zones"]] == ["z_top", "z_tie_a", "z_tie_b", "z_low"]
    assert first == second


def test_one_comarca_without_forecast_does_not_speak_for_all(monkeypatch):
    def fake(zone_id, _eng, _days, _today):
        return {"zone_id": zone_id, "species": "edulis", "_pct": 50.0, "from_forecast": zone_id != "sin"}

    monkeypatch.setattr(wk, "zone_weekend", fake)
    zone = _fake_zone({"edulis": 40})
    some = wk.build_weekend({"con": zone, "sin": zone}, date(2026, 11, 11))
    assert some["from_forecast"] and not some["all_from_forecast"]
    none = wk.build_weekend({"sin": zone}, date(2026, 11, 11))
    assert not none["from_forecast"] and not none["all_from_forecast"]


def test_the_page_keeps_letters_big_enough():
    import re
    from boletus_madrid.config import PROJECT_ROOT

    css = (PROJECT_ROOT / "web" / "finde.html").read_text(encoding="utf-8").split("<style>")[1].split("</style>")[0]
    assert min(float(x) for x in re.findall(r"font-size: ([\d.]+)px", css)) >= 14


def test_the_phone_shows_the_same_weekend_as_the_web():
    root = Path(__file__).resolve().parents[1]
    phone = (root / "mobile" / "src" / "screens" / "WeekendScreen.tsx").read_text(encoding="utf-8")
    page = (root / "web" / "finde.html").read_text(encoding="utf-8")
    for words in ("Ninguna comarca destaca este fin de semana. Van de mejor a peor.", "De mejor a peor, con la previsión de hoy.",
                  "Ahora mismo no tenemos la previsión. Esto es lo habitual en estas fechas.", "Ahora no tenemos su previsión: es lo habitual en estas fechas."):
        assert words in phone and words in page, words
    assert "%" not in phone.replace('"100%"', "") and "suitability" not in phone  # in words, no percentages
    assert 'apiBaseUrl={apiBaseUrl} onOpenDayOnMap={onOpenDayOnMap}' in (root / "mobile" / "src" / "screens" / "CalendarPermitsScreen.tsx").read_text(encoding="utf-8")


def test_the_weekend_permit_brings_what_the_assistant_needs():
    from boletus_madrid.config import DATA_DIR, load_zones_config
    from boletus_madrid.model.engine import BoletusEngine

    eng = BoletusEngine(pilot_dir=DATA_DIR / "zones" / "soria_pinar_grande", cfg=load_zones_config()["soria_pinar_grande"])
    today = date.today().replace(month=10, day=15)
    permit = wk.zone_weekend("soria_pinar_grande", eng, wk.weekend_days(today), today)["permit"]
    assert permit and permit["url"].startswith("https://") and "plan" in permit
    if permit["plan"]:
        assert permit["plan"]["url"] == permit["url"] and permit["plan"]["coto"] == permit["where"]

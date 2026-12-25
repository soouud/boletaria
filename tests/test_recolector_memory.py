"""Conversations: each question may lean on the previous one through the `memory` the app sends back."""

from datetime import date
import time

import pytest

from boletus_madrid.account.store import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import dates
from boletus_madrid.recolector.dates import find_date
from boletus_madrid.recolector.service import RecolectorService

TODAY = date(2026, 10, 14)  # Wednesday


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


@pytest.fixture()
def talk(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("RECOLECTOR_DAILY_USER_LIMIT", "50")
    monkeypatch.setattr(dates, "today_madrid", lambda: TODAY)
    service = RecolectorService(engine, AccountStore(tmp_path / "account.json"))

    def _talk(*messages, zone="guadarrama_lozoya", day="2026-10-14", memory=None, **kw):
        out = None
        for message in messages:
            out = service.chat(message=message, zone_id=zone, date_iso=day, species="edulis", plan_override="beta", allow_llm=False,
                               scenario="climatology", memory=memory, **kw)
            memory = out["memory"]
        return out
    return _talk


def _day(out):
    return out["context_summary"]["date"]


def test_place_is_kept_when_only_the_day_changes(talk):
    out = talk("¿Puedo ir a la Morcuera el sábado?", "¿y el domingo?")
    assert "La Morcuera (Rascafría) — domingo 18 de octubre de 2026" in out["reply"] and "Sigo con La Morcuera" in out["reply"]


def test_day_is_kept_when_only_the_place_changes(talk):
    out = talk("¿Puedo ir a la Morcuera el sábado?", "¿y a Casillas?")
    assert _day(out) == "2026-10-17" and out["reply"].startswith("**Casillas (Ávila)") and "sigo con el sábado 17" in out["reply"]


def test_permit_price_of_the_place_being_discussed(talk):
    reply = talk("¿Puedo ir a la Morcuera?", "¿cuánto cuesta el permiso?")["reply"]
    assert "Coto Micológico de Rascafría" in reply and "5 €" in reply and "Coto Micológico de Miraflores" not in reply


def test_closed_place_stays_closed(talk):
    for follow_up in ("¿y en noviembre?", "¿y con permiso?", "¿ha llovido?"):
        assert "cerrado a la recolección" in talk("¿Puedo ir a Valle de Iruelas?", follow_up)["reply"], follow_up


def test_uncovered_place_stays_uncovered(talk):
    assert "queda fuera" in talk("¿Puedo ir a La Pedriza?", "¿y mañana?")["reply"]


def test_same_kind_of_question(talk):
    out = talk("¿Cuál es el mejor sitio para ir?", "¿y mañana?")
    assert out["intent"] == "best_location" and _day(out) == "2026-10-15"
    assert talk("¿Qué permiso necesito en Canencia?", "¿y en Miraflores?")["intent"] == "permits_rules"


def test_there_means_the_recommended_spot(talk):
    best = talk("¿Cuál es el mejor sitio para ir?")
    out = talk("¿hace falta permiso allí?", memory=best["memory"])
    assert "El punto que te recomendé" in out["reply"]


def test_a_new_topic_does_not_drag_the_old_place(talk):
    for message in ("¿Cuál es el mejor sitio para ir?", "Dame el informe de la comarca", "¿Puedo coger setas en este punto?"):
        assert "Sigo con" not in talk("¿Puedo ir a la Morcuera?", message)["reply"], message
    assert "Morcuera (Rascafría)" not in talk("¿Puedo ir a la Morcuera?", "¿Cuál es el mejor sitio para ir?", "¿y mañana?")["reply"]


def test_thanks_do_not_erase_the_memory(talk):
    assert "La Morcuera" in talk("¿Puedo ir a la Morcuera?", "gracias", "¿y el domingo?")["reply"]


def test_choosing_among_places_with_the_same_name(talk):
    asked = talk("¿Puedo ir al Palancar?")
    assert "Hay varios sitios llamados" in asked["reply"]
    for answer in ("Bustarviejo", "el de Bustarviejo"):
        assert talk(answer, memory=asked["memory"])["reply"].startswith("**El Palancar (Bustarviejo)")
    assert "Hay varios" not in talk("el segundo", memory=asked["memory"])["reply"]


def test_changing_the_date_in_the_app_wins(talk):
    first = talk("¿Puedo ir a la Morcuera el sábado?")
    assert _day(talk("¿hace falta permiso?", day="2026-11-02", memory=first["memory"])) == "2026-11-02"


def test_a_new_conversation_or_an_old_memory_starts_blank(talk):
    first = talk("¿Puedo ir a la Morcuera el sábado?")["memory"]
    stale = {**first, "t": time.time() - 7 * 3600}
    for memory in (None, stale):
        assert "Morcuera (Rascafría)" not in talk("¿y el domingo?", memory=memory)["reply"]


@pytest.mark.parametrize("junk", ["x", [], {"v": 1}, {"v": 1, "t": "x"}, {"v": 1, "t": 1e999}, {"v": 2, "t": 0}])
def test_broken_memory_is_ignored(talk, junk):
    assert talk("¿y el domingo?", memory=junk)["reply"]


def test_forged_memory_cannot_invent_places(talk):
    now = time.time()
    fake = {"v": 1, "t": now, "zone": "nope", "places": [{"n": "Hayedo libre", "k": "paraje", "z": "sierra_rincon"}]}
    assert "Hayedo libre" not in talk("¿y el domingo?", memory=fake)["reply"]
    spot = {"v": 1, "t": now, "spot": {"lon": -3.5, "lat": 41.1, "z": "nope"}}
    assert talk("¿hace falta permiso allí?", memory=spot)["reply"]


def test_quick_buttons_ignore_the_memory_but_leave_one(talk):
    first = talk("¿Puedo ir a la Morcuera el sábado?")
    out = talk("¿Cuál es la mejor ubicación hoy?", memory=first["memory"], preset_id="best_location")
    assert _day(out) == "2026-10-14"
    assert talk("¿y mañana?", memory=out["memory"])["intent"] == "best_location"


@pytest.mark.parametrize("message, previous, expected", [
    ("¿y al día siguiente?", "2026-11-20", "2026-11-21"), ("¿y una semana después?", "2026-11-20", "2026-11-27"),
    ("¿y el día anterior?", "2026-11-20", "2026-11-19"), ("¿y el 25?", "2026-11-20", "2026-11-25"),
    ("¿y el año que viene?", "2026-11-20", "2027-11-20"), ("¿y el domingo?", "2026-11-20", "2026-11-22"),
    ("¿y el domingo?", "2026-10-17", "2026-10-18"), ("¿y el 3 de diciembre?", "2026-11-20", "2026-12-03"),
    ("¿y mañana?", "2026-11-20", "2026-10-15"),
])
def test_dates_after_a_previous_one(message, previous, expected):
    assert find_date(message, TODAY, TODAY, date.fromisoformat(previous)).day.isoformat() == expected


def test_bare_numbers_are_not_dates():
    for message in ("¿el 25 % está prohibido?", "¿el 5 kg es por persona?", "¿y a 1.200 m?"):
        assert find_date(message, TODAY, TODAY, TODAY) is None


def test_mobile_quick_actions_are_recognised(tmp_path, engine, monkeypatch):
    from boletus_madrid.api.server import create_app

    monkeypatch.setattr(dates, "today_madrid", lambda: TODAY)
    client = create_app(engine=engine, account_path=tmp_path / "account.json").test_client()
    r = client.post("/api/recolector/chat", json={"message": "¿Cuál es la mejor ubicación hoy?", "action": "best_location",
                                                  "zone": "guadarrama_lozoya", "date": "2026-10-20"})
    assert r.status_code == 200 and r.get_json()["context_summary"]["date"] == "2026-10-20" and r.get_json()["memory"]["v"] == 1


def test_crowd_questions(talk):
    first = talk("¿Habrá mucha gente en la Morcuera el sábado?")
    assert "afluencia alta" in first["reply"] and "estimación" in first["reply"] and "necesitas permiso" in first["reply"]
    tuesday = talk("¿y el martes?", memory=first["memory"])["reply"]
    assert "día laborable" in tuesday and "afluencia alta" not in tuesday and "Condiciones" not in tuesday
    assert "No sé si hay sitio para aparcar" in talk("¿y aparcar?", memory=first["memory"])["reply"]
    assert "Gente buscando setas" in talk("¿Habrá mucha gente el sábado?")["reply"]


def test_closed_place_does_not_mention_crowds(talk):
    reply = talk("¿Habrá gente en Iruelas?")["reply"]
    assert "cerrado a la recolección" in reply and "fluencia" not in reply


def test_cross_zone_alert_is_remembered(talk):
    first = talk("¿Puedo ir al hayedo en Sierra del Rincón?", zone="guadarrama_lozoya")
    assert "Hayedo de Montejo" in first["reply"] and first["memory"].get("alert")
    second = talk("¿y mañana?", zone="guadarrama_lozoya", memory=first["memory"])
    assert "Hayedo de Montejo" in second["reply"] and "prohibido" in second["reply"]


def test_all_zones_does_not_collide_with_single_zone_cache(talk):
    single = talk("¿Cuál es el mejor sitio para ir?", zone="guadarrama_lozoya")
    assert {s["zone_id"] for s in single["top_sectors"]} == {"guadarrama_lozoya"}
    all_z = talk("¿Cuál es el mejor sitio para ir?", zone="all")
    assert all_z["cached"] is False
    assert len({s["zone_id"] for s in all_z["top_sectors"]}) > 1

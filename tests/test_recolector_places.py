"""Recolector+ must answer about the place it is asked about, and permits come before the weather."""

from datetime import date
import json

import pytest

from boletus_madrid.account.store import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import dates, places
from boletus_madrid.recolector.context_builder import evaluate_permit_access, find_place_alert
from boletus_madrid.recolector.service import RecolectorService

LOZOYA = "guadarrama_lozoya"


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


@pytest.fixture()
def ask(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("RECOLECTOR_DAILY_USER_LIMIT", "50")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    service = RecolectorService(engine, AccountStore(tmp_path / "account.json"))

    def _ask(message, zone=LOZOYA, date="2026-10-20", **kw):
        return service.chat(message=message, zone_id=zone, date_iso=date, species="edulis", plan_override="beta",
                            **{"allow_llm": False, **kw})
    return _ask


def _names(engine, message, zone=LOZOYA):
    phrases = places.zone_phrases(engine.zones_cfg)
    return [(p["n"], p["k"]) for p in places.find_places(message, zone, tuple(x for ps in phrases.values() for x in ps))]


@pytest.mark.parametrize("zone, message, expected", [
    ("avila_gredos", "¿Puedo ir a Valle de Iruelas?", "cerrado a la recolección"),
    ("avila_gredos", "¿Cuál es el mejor sitio en Iruelas?", "cerrado a la recolección"),
    ("sierra_rincon", "¿Qué tal está el Hayedo de Montejo hoy?", "prohibido"),
    ("soria_urbion", "¿Puedo recolectar en la Laguna Negra?", "No recolectes"),
    (LOZOYA, "¿Se puede ir a setas a Peñalara?", "prohibido"),
])
def test_closed_places_get_a_no(ask, zone, message, expected):
    out = ask(message, zone)
    assert expected in out["reply"] and "https://" in out["reply"]
    assert "Óptimo para salir" not in out["reply"]
    assert not out["map_actions"] and out["recommended_spot"] is None


@pytest.mark.parametrize("message, name", [
    ("¿Puedo ir a la Morcuera?", "La Morcuera"),
    ("puedo ir a la morcuera", "La Morcuera"),
    ("¿Qué tal Rascafría?", "Rascafría"),
    ("quiero ir a Casillas", "Casillas"),  # the town in Ávila, not a spot called Las Casillas nearby
    ("¿Qué tal por La Hiruela?", "La Hiruela"),
    ("Puerto de Canencia mañana", "Puerto de Canencia"),
    ("el castañar del Tiemblo", "El Tiemblo"),
    ("¿Hay setas en San Leonardo?", "San Leonardo de Yagüe"),
])
def test_finds_the_place(engine, message, name):
    assert [n for n, _ in _names(engine, message)] == [name]


@pytest.mark.parametrize("message", [
    "¿Cuál es el mejor sitio para ir?", "¿Puedo coger setas en el pinar?", "¿Qué tal mañana?", "¿Puedo ir al monte sin permiso?",
    "quiero una zona con castaños y robles", "¿Hay níscalos en el robledal?", "Dime la mejor ubicación en Lozoya - Morcuera",
    "¿Puedo acceder al coto con los permisos de mi cartera?", "Quiero salir con los niños por la mañana",
])
def test_ordinary_words_are_not_places(engine, message):
    assert _names(engine, message) == []


def test_place_answer_puts_the_permit_first(ask):
    out = ask("¿Puedo ir a la Morcuera?")
    reply = out["reply"]
    assert "Óptimo para salir" not in reply
    assert reply.index("necesitas permiso") < reply.index("Condiciones ese día")
    assert "Coto de Rascafría" in reply and "rascafria.org" in reply
    # Every new account carries sample permits: they must never read as a real one
    assert "demostración y no vale" in reply and "Ya lo tienes" not in reply
    assert out["map_actions"] and out["map_actions"][0]["zone_id"] == LOZOYA


def test_answer_depends_on_the_date(ask):
    assert "Solo en otoño" in ask("¿Puedo ir a la Morcuera?", date="2026-07-20")["reply"]
    assert "Solo en otoño" not in ask("¿Puedo ir a la Morcuera?")["reply"]


def test_answer_matches_the_map(ask, engine):
    """The spot offered by the chat is legal in the inspector, whatever the place."""
    for message, zone in (("¿Puedo ir a Navacerrada?", "alto_guadarrama"), ("¿Puedo ir a El Tiemblo?", "avila_gredos"),
                          ("¿Puedo ir a Vinuesa?", "soria_urbion")):
        spot = ask(message, zone)["map_actions"][0]
        point = engine.inspect_point(lon=spot["lon"], lat=spot["lat"], species="edulis", target_date="2026-10-20", zone_id=spot["zone_id"])
        assert point["legal"]["zone_id"] != 0 and not point.get("fire")


def test_burnt_and_uncovered_places(ask):
    assert "ha ardido" in ask("¿Puedo ir a Casavieja?", "avila_gredos")["reply"]
    out = ask("¿Puedo ir a La Pedriza?")
    assert "fuera de las comarcas" in out["reply"] and "Óptimo" not in out["reply"] and not out["map_actions"]
    assert "No tengo localizado «Matalascañas»" in ask("¿Puedo ir a Matalascañas?")["reply"]


@pytest.fixture()
def winter(monkeypatch):
    monkeypatch.setattr(dates, "today_madrid", lambda: date(2026, 12, 22))


def test_date_written_in_the_question_beats_the_selected_one(ask, winter):
    july = ask("¿Puedo ir a la Morcuera en julio?")
    assert july["context_summary"]["date"] == "2027-07-15"
    assert "«en julio» como todo julio de 2027" in july["reply"] and "Solo en otoño" in july["reply"]
    # No forecast for July: typical weather, never today's, and the map opens on that day
    assert "todavía no hay previsión" in july["reply"] and "Condiciones habituales" in july["reply"]
    assert all(a["date"] == "2027-07-15" and "date=2027-07-15" in a["studio_url"] for a in july["map_actions"])


def test_written_date_survives_a_change_of_comarca(ask, winter):
    out = ask("quiero ir a Casillas el 1 de noviembre")
    assert out["context_summary"]["zone_id"] == "avila_gredos" and "lunes 1 de noviembre de 2027" in out["reply"]


def test_month_across_the_legal_season_is_flagged(ask, winter):
    assert "Ojo con el día" in ask("¿Puedo ir a la Morcuera en septiembre?")["reply"]
    assert "Ojo con el día" not in ask("¿Puedo ir a la Morcuera en octubre?")["reply"]


def test_quick_buttons_keep_the_selected_date(ask, winter):
    out = ask("¿Cuál es la mejor ubicación hoy?", preset_id="best_location")
    assert out["context_summary"]["date"] == "2026-10-20"
    assert ask("¿Puedo ir hoy a la Morcuera?")["context_summary"]["date"] == "2026-12-22"


def test_general_questions_always_mention_permits(ask):
    for message in ("¿Qué tal el fin de semana?", "¿Cómo está la humedad?"):
        assert "Antes de ir, el permiso" in ask(message)["reply"]


def test_all_comarcas_are_compared(ask):
    zones = {s["zone_id"] for s in ask("¿Cuál es el mejor sitio en todas las comarcas?", zone="all")["top_sectors"]}
    assert len(zones) > 1


def test_language_model_never_replaces_the_permit_part(ask, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(RecolectorService, "_call_gemini_text", staticmethod(lambda *a, **k: "Ve tranquilo, es zona libre."))
    reply = ask("¿Cómo está la Morcuera?", allow_llm=True)["reply"]
    assert reply.index("necesitas permiso") < reply.index("Ve tranquilo")
    assert "Ve tranquilo" not in ask("¿Puedo ir a La Pedriza?", allow_llm=True)["reply"]
    assert "Antes de ir, el permiso" in ask("¿Cómo está la humedad?", allow_llm=True)["reply"]


def test_index_is_consistent(engine):
    for p in json.loads(places.PLACES_PATH.read_text(encoding="utf-8"))["lugares"]:
        assert p["k"] == "fuera" or p["z"] in engine.zones_cfg
        assert ("c" in p) != ("lon" in p) or p["k"] == "fuera"


def test_place_alerts():
    assert find_place_alert("¿Cuál es el mejor sitio para ir?", "avila_gredos") is None
    assert find_place_alert("¿Qué permiso necesito en Montejo?", "sierra_rincon") is None
    # Fire advice only where there was a fire, and only if no place is named
    assert find_place_alert("¿Cómo afecta el incendio?", "sierra_oeste")
    assert find_place_alert("¿Cómo afecta el incendio?", "sierra_oeste", general=False) is None
    assert find_place_alert("¿Cómo afecta el incendio?", "soria_urbion") is None
    # Another beech wood is not the one in Montejo
    assert find_place_alert("¿Hay setas en el hayedo?", "segovia_montes") is None


def test_unverified_owner_is_not_presented_as_a_coto():
    legal = {"zone_id": 1, "label": "Sin verificar", "municipality": "Titular sin verificar",
             "permit_note": "Confirma quién es el titular.", "permit_tokens": []}
    res = evaluate_permit_access(legal, zone_id="avila_gredos", zone_name="Gredos", target_date_iso="2026-10-20",
                                 user_permits=[])
    assert res["status"] == "unverified" and res["can_access"] is False
    assert "coto regulado de Titular" not in res["detail_es"]


def test_sample_permits_authorize_nothing():
    legal = {"zone_id": 1, "label": "Regulado", "municipality": "Rascafría", "permit_tokens": ["rascafria"]}
    permit = {"coto_name": "Coto de Rascafría", "municipality": "Rascafría", "code": "X", "valid_to": "2026-12-31"}
    kw = dict(zone_id=LOZOYA, zone_name="Lozoya", target_date_iso="2026-10-20")
    assert evaluate_permit_access(legal, user_permits=[permit], **kw)["can_access"] is True
    sample = evaluate_permit_access(legal, user_permits=[{**permit, "is_demo": True}], **kw)
    assert sample["can_access"] is False and "demostración" in sample["detail_es"]


def test_hayedo_and_restored_towns_and_non_places(engine, ask):
    # «hayedo» must never hijack to Hayedo de Tejera Negra (fuera)
    assert _names(engine, "¿Hay setas en el hayedo?", "segovia_montes") == []
    hayedo_reply = ask("¿Puedo ir al hayedo en Sierra del Rincón?", zone=LOZOYA)["reply"]
    assert "Hayedo de Montejo" in hayedo_reply and "prohibido" in hayedo_reply and "Tejera Negra" not in hayedo_reply
    # Sentence-initial capitalized place without '¿'
    assert [n for n, _ in _names(engine, "Rascafría está bien para ir a por boletus?")] == ["Rascafría"]
    # Restored key municipalities + no false hit on Sierra de Guadarrama
    for msg, expected in (
        ("¿Puedo ir a El Espinar?", "El Espinar"),
        ("¿Puedo ir a Navas del Rey?", "Navas del Rey"),
        ("¿Puedo ir a El Arenal?", "El Arenal"),
        ("¿Puedo ir a Guadarrama?", "Guadarrama"),
        ("¿Puedo ir a San Rafael?", "San Rafael"),
    ):
        assert [n for n, _ in _names(engine, msg, "alto_guadarrama")] == [expected]
    assert _names(engine, "¿Qué tal en la Sierra de Guadarrama?", "alto_guadarrama") == []
    # Common non-places never trigger unknown_place
    assert places.unknown_place("¿Puedo ir en Semana Santa?") is None
    assert places.unknown_place("¿Puedo ir al Parque Nacional?") is None
    # Asking for unburned spots in Gredos is not blocked by the fire alert
    assert find_place_alert("¿Cuál es el mejor sitio en Gredos que no esté quemado?", "avila_gredos") is None

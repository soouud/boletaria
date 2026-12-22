"""Recolector+ must never give a green light to a place that is closed or prohibited."""

import pytest

from boletus_madrid.account.store import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector.context_builder import evaluate_permit_access, find_place_alert
from boletus_madrid.recolector.service import RecolectorService


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    return RecolectorService(MultiZoneEngine(), AccountStore(tmp_path_factory.mktemp("rec") / "account.json"))


@pytest.fixture(autouse=True)
def _no_daily_limit(monkeypatch):
    monkeypatch.setenv("RECOLECTOR_DAILY_USER_LIMIT", "50")


def _ask(service, zone, message):
    return service.chat(message=message, zone_id=zone, date_iso="2026-10-20", species="edulis",
                        plan_override="beta", allow_llm=False)


@pytest.mark.parametrize("zone, message, expected", [
    ("avila_gredos", "¿Puedo ir a Valle de Iruelas?", "cerrado a la recolección"),
    ("avila_gredos", "¿Cuál es el mejor sitio en Iruelas?", "cerrado a la recolección"),
    ("sierra_rincon", "¿Qué tal está el Hayedo de Montejo hoy?", "prohibido"),
    ("soria_urbion", "¿Puedo recolectar en la Laguna Negra?", "No recolectes"),
    ("guadarrama_lozoya", "¿Se puede ir a setas a Peñalara?", "prohibido"),
])
def test_closed_places_get_a_no(service, zone, message, expected):
    out = _ask(service, zone, message)
    assert expected in out["reply"] and "https://" in out["reply"]
    assert "Óptimo para salir" not in out["reply"]
    assert not out["map_actions"] and out["recommended_spot"] is None


def test_normal_questions_are_unaffected():
    assert find_place_alert("¿Cuál es el mejor sitio para ir?", "avila_gredos") is None
    assert find_place_alert("¿Qué permiso necesito en Montejo?", "sierra_rincon") is None
    # Fire advice only where there was a fire
    assert find_place_alert("¿Cómo afecta el incendio?", "sierra_oeste")
    assert find_place_alert("¿Cómo afecta el incendio?", "soria_urbion") is None


def test_unverified_owner_is_not_presented_as_a_coto():
    legal = {"zone_id": 1, "label": "Sin verificar", "municipality": "Titular sin verificar",
             "permit_note": "Confirma quién es el titular.", "permit_tokens": []}
    res = evaluate_permit_access(legal, zone_id="avila_gredos", zone_name="Gredos", target_date_iso="2026-10-20",
                                 user_permits=[])
    assert res["status"] == "unverified" and res["can_access"] is False
    assert "coto regulado de Titular" not in res["detail_es"]

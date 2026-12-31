"""Unit and integration tests for Recolector+ permit hardening fixes."""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

from boletus_madrid.account.store import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import permits
from boletus_madrid.recolector.service import RecolectorService


@pytest.mark.parametrize(
    "question",
    [
        "Quiero saber si tengo permiso para Cantalojas",
        "Dime si tengo permiso para Neila",
        "¿Me puedes decir si tengo permiso de Montes de Soria?",
        "¿Puedo saber si tengo permiso para Cantalojas?",
        "¿Tengo el permiso de Montes de Soria?",
        "¿Con mi permiso puedo ir a Cantalojas?",
        "¿Me vale mi permiso en Neila?",
        "¿Puedo ir a Cantalojas con mi permiso?",
    ],
)
def test_wallet_questions_are_not_hijacked_as_covers(question):
    parsed = permits.read(question)
    assert parsed is not None, question
    assert parsed["kind"] == "wallet", parsed
    assert parsed["rest"] == question


@pytest.mark.parametrize(
    "question,expected_permit",
    [
        ("Si tengo el permiso de Montes de Soria, ¿puedo ir a Quintanar?", "montes de soria"),
        ("Tengo el permiso de Montes de Soria, ¿puedo ir a Quintanar?", "montes de soria"),
        ("Tengo permiso de Cantalojas, ¿puedo recoger en Galve?", "cantalojas"),
        ("Si tengo permiso de Cantalojas, ¿puedo recoger en Galve?", "cantalojas"),
        ("Si tengo el permiso de Cantalojas, ¿me vale en Galve?", "cantalojas"),
        ("¿Me vale el permiso de Montes de Soria en Neila?", "montes de soria"),
    ],
)
def test_hypothetical_si_tengo_cross_zone_stays_covers(question, expected_permit):
    parsed = permits.read(question)
    assert parsed is not None, question
    assert parsed["kind"] == "covers", parsed
    assert parsed["permit"] == expected_permit, parsed


def test_non_wallet_best_location_and_buy_queries_stay_none():
    for question in (
        "¿Cuál es la mejor ubicación y puedo acceder con mis permisos?",
        "¿Cómo saco mi permiso de Neila?",
        "¿Cuánto cuesta el permiso de Galve?",
        "¿Necesito permiso en Neila?",
    ):
        assert permits.read(question) is None, question
    cov = permits.read("¿Me vale el permiso de Montes de Soria en Neila?")
    assert cov is not None and cov["kind"] == "covers"


def test_held_for_expired_permit_is_safe_without_stopiteration():
    acc = {
        "shares": {"coto": 100.0, "prohibido": 0.0, "otono": 0.0, "sin_confirmar": 0.0, "sin_coto": 0.0},
        "burnt_pct": 0.0,
        "groups": [
            {
                "kind": "coto",
                "who": "Cantalojas",
                "pct": 100.0,
                "info": {
                    "zone_id": 1,
                    "municipality": "Cantalojas",
                    "permit_tokens": ["cantalojas"],
                    "label": "Regulado — Cantalojas",
                },
            }
        ],
    }
    fake_expired_res = {
        "status": "permit_expired",
        "can_access": False,
        "requires_permit": True,
        "municipality": "Cantalojas",
        "matching_permit": {
            "coto_name": "Cantalojas",
            "code": "CAN-OLD",
            "valid_from": "2025-10-01",
            "valid_to": "2025-10-31",
            "reason": "caducó el 2025-10-31",
        },
    }
    with patch.object(permits, "evaluate_permit_access", return_value=fake_expired_res):
        # Empty permits list would previously raise StopIteration in next(...)
        reply = permits.held_for("Cantalojas", acc, [], "cantalojas_galve", "Cantalojas – Galve", "2027-10-25")
    assert "CAN-OLD" in reply
    assert "31 de octubre de 2025" in reply

    # Also safe when matching_permit is omitted completely
    fake_no_match = dict(fake_expired_res, matching_permit=None)
    with patch.object(permits, "evaluate_permit_access", return_value=fake_no_match):
        reply_none = permits.held_for("Cantalojas", acc, [], "cantalojas_galve", "Cantalojas – Galve", "2027-10-25")
    assert "fuera de vigencia" in reply_none


def test_missing_cotos_for_multi_coto_overlap():
    acc = {
        "shares": {"coto": 100.0, "prohibido": 0.0, "otono": 0.0, "sin_confirmar": 0.0, "sin_coto": 0.0},
        "burnt_pct": 0.0,
        "groups": [
            {
                "kind": "coto",
                "who": "Cantalojas",
                "pct": 60.0,
                "info": {
                    "zone_id": 1,
                    "municipality": "Cantalojas",
                    "permit_tokens": ["cantalojas"],
                    "label": "Regulado — Cantalojas",
                },
            },
            {
                "kind": "coto",
                "who": "Galve de Sorbe",
                "pct": 40.0,
                "info": {
                    "zone_id": 1,
                    "municipality": "Galve de Sorbe",
                    "permit_tokens": ["galve de sorbe"],
                    "label": "Regulado — Galve de Sorbe",
                },
            },
        ],
    }
    my_permits = [
        {
            "coto_name": "Cantalojas",
            "municipality": "Cantalojas",
            "code": "CAN-7",
            "valid_from": "2027-10-01",
            "valid_to": "2027-10-31",
            "is_demo": False,
        }
    ]
    text = permits.held_for("Paraje compartido", acc, my_permits, "cantalojas_galve", "Cantalojas – Galve", "2027-10-25")
    assert "**Sí:**" in text
    assert "**No tienes ninguno guardado**" in text
    missing = permits.missing_cotos_for(acc, my_permits, "cantalojas_galve", "Cantalojas – Galve", "2027-10-25")
    assert missing == ["Galve de Sorbe"]


@pytest.fixture(scope="module")
def permit_service(tmp_path_factory):
    store = AccountStore(tmp_path_factory.mktemp("cuenta_hard") / "a.json")
    for p in list(store.get_user()["permits"]):
        store.delete_permit(p["id"])
    store.add_permit(
        coto_name="Cantalojas",
        municipality="Cantalojas",
        code="CAN-99",
        valid_from="2027-10-01",
        valid_to="2027-10-31",
    )
    service = RecolectorService(MultiZoneEngine(), store)
    service._consume_chat_quota = lambda **k: ({"remaining": 9}, None)
    return service


def test_si_tengo_permiso_checks_wallet_and_omits_redundant_upload_blurb(permit_service):
    out = permit_service.chat(
        message="Quiero saber si tengo permiso para Cantalojas",
        zone_id="cantalojas_galve",
        date_iso="2027-10-25",
        species="edulis",
        scenario="climatology_10y",
        plan_override="beta",
        allow_llm=False,
    )
    reply = out["reply"]
    assert reply.startswith("**Sí:** tu permiso «Cantalojas» (CAN-99)")
    assert "Dime a qué pueblo" not in reply
    assert "¿Ya tienes tu documento o licencia del coto?" not in reply


def test_fire_warning_leads_when_burnt_pct_at_least_50(permit_service):
    burnt_acc = {
        "shares": {"coto": 100.0, "prohibido": 0.0, "otono": 0.0, "sin_confirmar": 0.0, "sin_coto": 0.0},
        "burnt_pct": 68.0,
        "groups": [
            {
                "kind": "coto",
                "who": "Cantalojas",
                "pct": 100.0,
                "info": {
                    "zone_id": 1,
                    "municipality": "Cantalojas",
                    "permit_tokens": ["cantalojas"],
                    "label": "Regulado — Cantalojas",
                },
            }
        ],
    }
    ctx = {
        "date": "2027-10-25",
        "zone_name": "Cantalojas – Galve de Sorbe",
        "normativa": {
            "user_permits": [
                {
                    "coto_name": "Cantalojas",
                    "municipality": "Cantalojas",
                    "code": "CAN-99",
                    "valid_from": "2027-10-01",
                    "valid_to": "2027-10-31",
                    "is_demo": False,
                }
            ]
        },
    }
    fake_place = {"n": "Cantalojas", "k": "municipio", "z": "cantalojas_galve"}
    with patch("boletus_madrid.recolector.service.places.place_mask", return_value=np.ones((2, 2), dtype=bool)), patch(
        "boletus_madrid.recolector.service.places.access_summary", return_value=burnt_acc
    ):
        reply = permit_service._permit_answer({"kind": "wallet", "permit": "", "rest": ""}, ctx, [fake_place])
    assert reply.index("- **Incendio:**") < reply.index("**Sí:**")

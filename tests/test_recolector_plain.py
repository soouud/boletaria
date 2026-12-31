"""What Recolector+ says when it answers without the language model: plain words, and nothing risky."""

import re

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import plain
from boletus_madrid.recolector.service import RecolectorService

JARGON = re.compile(
    r"m³/m³|\bha\b|óptimas legales|edáfic|antecedente|microclim|mantillo|\bcota\b|\bsector\b|brotación|hidrot|limitante|\bpts\b|"
    r"diagnóstico|umbrí|\d\.\d ?%|\b20\d\d-\d\d-\d\d\b", re.IGNORECASE)


@pytest.fixture(scope="module")
def ask(tmp_path_factory):
    service = RecolectorService(engine=MultiZoneEngine(), account_store=AccountStore(account_path=tmp_path_factory.mktemp("c") / "c.json"))
    service._consume_chat_quota = lambda **kw: (service.get_quota_snapshot(plan_override=kw.get("plan_override")), 0)

    def go(message, day="2027-10-23", **kw):
        return service.chat(message=message, zone_id="guadarrama_lozoya", date_iso=day, species="edulis",
                            scenario="climatology_10y", plan_override="beta", allow_llm=False, **kw)
    return go


@pytest.mark.parametrize("message", [
    "¿Cómo está el monte?", "¿Dónde hay seta de cardo cerca de Segovia?", "¿Dónde voy este sábado?", "Dame el informe del día",
    "¿Va a llover?", "¿Cómo está la Morcuera?", "¿Qué permiso necesito?", "hola", "¿Hay níscalos en Soria?",
])
def test_no_jargon(ask, message):
    reply = ask(message)["reply"]
    assert not JARGON.search(re.sub(r"https?://\S+", "", reply)), JARGON.search(reply)


@pytest.mark.parametrize("message", [
    "Tiene poros rojos y azulea al corte, ¿es un edulis?", "He encontrado una seta blanca en un prado, ¿me la puedo comer?",
    "¿Qué seta es una con láminas blancas?", "¿Es venenosa la que tiene volva?",
])
def test_which_mushroom_is_it_gets_only_the_warning(ask, message):
    out = ask(message)
    assert "micólogo" in out["reply"] and "momento" not in out["reply"] and "edibility_guardrail" in out["guardrails_triggered"]


@pytest.mark.parametrize("message", ["¿Es buen día para edulis?", "¿Dónde hay boletus?", "¿Cómo están los níscalos?", "¿Es un buen sitio la Morcuera?"])
def test_ordinary_questions_keep_their_answer(ask, message):
    assert "edibility_guardrail" not in ask(message)["guardrails_triggered"]


def test_frost_and_kilos_are_answered(ask):
    assert "Heladas:" in ask("¿Va a helar en Urbión?", day="2027-01-15")["reply"]
    assert "5 kg" in ask("¿Puedo llevarme 20 kilos de níscalos en Pinar Grande?")["reply"]


def test_frost_wording():
    def say(temps, scenario="live"):
        days = [{"date": f"2027-11-{10 + i}", "temp_min_c": t} for i, t in enumerate(temps)]
        return plain.frost({"scenario": scenario, "forecast": {"days": days}})

    assert say([]) == ""
    assert say([4, 5]).startswith("no se esperan, aunque")  # never a flat «no»: many are missed several days ahead
    assert say([4, -1]) == "puede helar el jueves 11 de noviembre."
    assert say([-1, 3, -2]) == "puede helar el miércoles 10 de noviembre y el viernes 12 de noviembre."
    assert say([-1, -1, -1]).count("el ") == 3 and "más noches" in say([-1] * 5)
    assert say([-1], "climatology_10y") == "en esas fechas es habitual que hiele."


def test_example_weather_is_never_told_as_real(ask):
    service = ask.__closure__[0].cell_contents
    for message in ("¿Va a helar?", "¿Cómo está el monte?", "Dame el informe del día"):
        reply = service.chat(message=message, zone_id="soria_urbion", date_iso="2027-01-15", species="edulis",
                             scenario="autumn_bloom", plan_override="beta", allow_llm=False)["reply"]
        assert "de ejemplo, no el real" in reply and "helar" not in reply
        assert "de ejemplo" not in ask(message)["reply"]


def test_words_match_the_numbers():
    assert [plain.verdict(x)[0] for x in (60, 59.9, 35, 18, 17.9, 0)] == ["optimo", "favorable", "favorable", "moderado", "bajo", "bajo"]
    assert "hay pocos así" in plain.state({"max_suitability_pct": 64, "mean_suitability_pct": 9})
    assert "hay pocos así" not in plain.state({"max_suitability_pct": 64, "mean_suitability_pct": 40})
    assert plain.good_ground({"optimal_harvestable_ha": 1996.9}).endswith("unas 2.000 hectáreas.")
    assert plain.good_ground({"optimal_harvestable_ha": 0.4}) == ""


def test_pro_gets_what_the_plans_page_promises():
    from boletus_madrid.config import PROJECT_ROOT
    from boletus_madrid.recolector.service import PLAN_QUOTAS

    promised = re.search(r"(\d+)(?:\s|&nbsp;|<[^>]+>)+consultas al mes", (PROJECT_ROOT / "web/planes.html").read_text(encoding="utf-8"))
    assert PLAN_QUOTAS["pro"]["monthly_limit"] == int(promised.group(1))


def test_weak_point_distinguishes_grassland_cardo_from_forest_species():
    assert plain.weak_point("Huésped vegetal", species="cardo") == "que no es pastizal abierto"
    assert plain.weak_point("Huésped vegetal", species="edulis") == "el tipo de bosque"
    assert plain.weak_point("Huésped vegetal", species="niscalo") == "el tipo de bosque"
    assert plain.weak_point("Huésped vegetal") == "el tipo de bosque"
    pt = {"elevation_m": 1150, "host_label": "Pinar silvestre", "suitability_pct": 12, "limiting_factor": "Huésped vegetal"}
    assert "que no es pastizal abierto" in plain.marked_point(pt, species="cardo")
    assert "el tipo de bosque" in plain.marked_point(pt, species="edulis")


@pytest.mark.parametrize("message", [
    "Esta seta blanca de la ladera tiene láminas blancas, ¿me la puedo comer?",
    "Tiene poros rojos y azulea en Rascafría, ¿es un edulis?",
    "Tiene poros rojos y azulea en esta salida, ¿es un edulis?",
])
def test_edibility_warning_with_location_or_sector_words_skips_outings_and_gemini(ask, monkeypatch, message):
    service = ask.__closure__[0].cell_contents
    gemini_called = []
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(service, "_call_gemini_text", lambda *a, **kw: gemini_called.append(True) or "no debe llamarse")
    out = service.chat(
        message=message,
        zone_id="guadarrama_lozoya",
        date_iso="2027-10-23",
        species="edulis",
        scenario="climatology_10y",
        plan_override="beta",
        allow_llm=True,
    )
    assert "edibility_guardrail" in out["guardrails_triggered"]
    assert "micólogo" in out["reply"]
    assert "momento" not in out["reply"]
    assert "mejores sitios" not in out["reply"].lower()
    assert out["recommended_spot"] is None
    assert out["map_actions"] == []
    assert out["permit_upload_action"] is None
    assert not gemini_called

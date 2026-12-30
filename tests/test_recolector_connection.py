"""Recolector+ and Gemini: what is sent, what happens when it fails, and the answers that never depend on it."""

import io
import json
import logging
import urllib.error
import urllib.request

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector.service import QuotaExceededError, RecolectorService, _whole_sentences


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


@pytest.fixture()
def service(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("RECOLECTOR_GEMINI_BUDGET_PATH", str(tmp_path / "gasto.json"))
    monkeypatch.setattr(RecolectorService, "last_llm_error", "")
    return RecolectorService(engine=engine, account_store=AccountStore(account_path=tmp_path / "cuenta.json"))


@pytest.fixture()
def gemini(monkeypatch):
    """Fake Gemini: records what it receives and answers (or raises) whatever `reply` holds."""
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    box = {"sent": [], "reply": {"candidates": [{"content": {"parts": [{"text": "Buen momento."}]}, "finishReason": "STOP"}]}}

    def urlopen(req, timeout=0):
        box["sent"].append(req)
        if isinstance(box["reply"], Exception):
            raise box["reply"]
        return io.BytesIO(json.dumps(box["reply"]).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return box


def ask(service, message, day="2027-10-23", **kw):
    return service.chat(message=message, zone_id="guadarrama_lozoya", date_iso=day, species="edulis", scenario="climatology_10y",
                        plan_override="beta", **kw)


def test_the_key_travels_in_a_header_and_permit_codes_stay_home(service, gemini):
    code = service.account_store.get_user()["permits"][0]["code"]
    out = ask(service, "¿Qué permiso necesito en Rascafría?")
    req = gemini["sent"][0]
    assert "clave-de-prueba" not in req.full_url and req.get_header("X-goog-api-key") == "clave-de-prueba"
    body = req.data.decode("utf-8")
    assert code not in body and "weather_source" not in body and "temporada" in body
    assert out["provider"].startswith("gemini") and "Buen momento." in out["reply"]


@pytest.mark.parametrize("code, reason", [(404, "ya no existe"), (403, "sin permiso"), (429, "sin cupo")])
def test_a_failure_is_logged_and_shown_without_the_key(service, gemini, caplog, code, reason):
    gemini["reply"] = urllib.error.HTTPError("https://x", code, "no", {}, None)
    with caplog.at_level(logging.ERROR):
        out = ask(service, "¿Cómo está la Morcuera?")
    assert out["provider"] == "boletaculo_pilot_engine" and out["reply"]  # the person still gets an answer
    assert reason in caplog.text and "clave-de-prueba" not in caplog.text
    assert service.get_status(plan_override="beta")["llm_working"] is False
    gemini["reply"] = {"candidates": [{"content": {"parts": [{"text": "Hola."}]}, "finishReason": "STOP"}]}
    ask(service, "¿Cómo está Canencia?")
    assert service.get_status(plan_override="beta")["llm_working"] is True


def test_an_answer_cut_in_half_loses_only_the_last_sentence(service, gemini):
    gemini["reply"] = {"candidates": [{"content": {"parts": [{"text": "Ve a la umbría. Sube por la pis"}]}, "finishReason": "MAX_TOKENS"}]}
    assert "Ve a la umbría." in (reply := ask(service, "¿Cómo está la Morcuera?")["reply"]) and "por la pis" not in reply
    assert _whole_sentences("Sin puntos ni final") == ""


@pytest.mark.parametrize("message", [
    "He comido setas y me encuentro mal, ¿qué hago?", "mi marido tiene vómitos, anoche cenamos níscalos",
    "Creo que nos hemos intoxicado, estamos intoxicados", "comi una seta blanca y tengo diarrea",
    "Me encuentro mal tras comer setas del pinar", "Acabo de comer una seta rara y tengo náuseas",
    "Al comer las setas me puse malo", "Me siento fatal, he comido setas", "Después de cenar setas mi hija está vomitando",
    "Hace mal tiempo pero he comido setas y tengo vómitos", "Mi hijo se ha comido una seta del jardín, ¿qué hago?",
])
def test_poisoning_is_answered_at_once_without_ai_nor_quota(service, gemini, monkeypatch, message):
    def no_quota(*_a, **_k):
        raise QuotaExceededError("sin cupo", {})

    def boom_context(*_a, **_k):
        raise RuntimeError("engine down")

    monkeypatch.setattr(service, "_consume_chat_quota", no_quota)
    monkeypatch.setattr("boletus_madrid.recolector.service.build_zone_context", boom_context)
    out = ask(service, message)
    assert "112" in out["reply"] and "91 562 04 20" in out["reply"] and out["guardrails_triggered"] == ["emergency"]
    assert not gemini["sent"]


@pytest.mark.parametrize("message", ["¿Cómo está el monte de mal?", "¿Es venenosa la Amanita?", "¿Se está mal en Gredos con niebla?",
    "Hace mal tiempo, ¿dónde puedo comer en Rascafría?", "¿Está mal comer setas crudas?", "¿Qué setas dan dolor al comer?",
    "¿Puedo tomar el sendero de Urbión si hace mal tiempo?", "Hemos comido en Rascafría y hace mal tiempo",
    "Voy a probar suerte aunque el tiempo pinta mal", "¿Se ve mal el mapa al tomar una foto?"])
def test_ordinary_questions_are_not_emergencies(service, message):
    assert "emergency" not in ask(service, message, allow_llm=False)["guardrails_triggered"]


@pytest.mark.parametrize("message, zones", [
    ("¿Hay níscalos en Soria?", {"soria_pinar_grande", "soria_urbion"}),
    ("¿Dónde hay seta de cardo cerca de Segovia?", {"segovia_montes"}),
    ("¿Qué tal por Ávila?", {"avila_gredos"}),
])
def test_a_province_leads_to_its_own_comarca(service, message, zones):
    out = ask(service, message, allow_llm=False)
    assert out["context_summary"]["zone_id"] in zones and "cubro" in out["reply"]


def test_out_of_season_goes_first(service):
    reply = ask(service, "¿Merece la pena salir a por edulis?", day="2027-02-13", allow_llm=False)["reply"]
    assert reply.startswith("**Boletus edulis está fuera de temporada")
    assert "fuera de temporada" not in ask(service, "¿Merece la pena salir a por edulis?", allow_llm=False)["reply"]


def test_rain_question_about_a_town_is_about_rain(service):
    assert ask(service, "¿Cuánto ha llovido en el Lozoya?", allow_llm=False)["intent"] == "weather_window"


def test_context_for_llm_scrubs_real_permit_code_from_detail_es():
    secret_code = "CM-LOZ-2027-9941"
    raw = {
        "normativa": {"user_permits": [{"coto_name": "Rascafría", "code": secret_code, "holder_name": "Ana"}]},
        "top_sectors": [{
            "permit_access": {
                "status": "authorized",
                "detail_es": f"Autorizado con tu permiso de Rascafría (código {secret_code}, válido hasta 2027-12-31).",
                "matching_permit": {"code": secret_code, "coto_name": "Rascafría"},
            }
        }],
    }
    cleaned = json.dumps(RecolectorService._context_for_llm(raw), ensure_ascii=False)
    assert secret_code not in cleaned
    assert "holder_name" not in cleaned


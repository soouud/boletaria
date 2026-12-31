"""What people read about poisonous mushrooms, what a photo keeps, and what a saved spot changes."""

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.recolector import toxic
from boletus_madrid.recolector.service import COOKING_NOTICE_ES, EMERGENCY_REPLY_ES, QuotaExceededError, RecolectorService


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    folder = tmp_path_factory.mktemp("refinado")
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    save_raster_stack(folder / "pilot", *build_pilot_static_layers(cfg))
    return BoletusEngine(pilot_dir=folder / "pilot", cfg=cfg, findings_store=FindingsStore(db_path=folder / "findings.db"))


@pytest.fixture
def service(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_DISABLE_VENV_VISION", "1")
    monkeypatch.setenv("RECOLECTOR_DAILY_USER_LIMIT", "500")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return RecolectorService(engine, AccountStore(tmp_path / "a.json"), checkpoint_path=tmp_path / "no-existe.pt")


def ask(service, message, **more):
    return service.chat(message=message, date_iso="2026-10-18", species="edulis", scenario="climatology_10y", plan_override="beta", **more)


# ------------------------------------------------------------------ 1. may I eat it?
@pytest.mark.parametrize("message, name", [
    ("¿La Amanita phalloides se come?", "Amanita phalloides"), ("se come la amanita faloide", "Amanita phalloides"),
    ("¿Cómo cocino Amanita phalloides?", "Amanita phalloides"), ("¿Es buena la oronja verde?", "Amanita phalloides"),
    ("oronjas verdes fritas", "Amanita phalloides"), ("He cogido cicutas verdes, ¿las frío?", "Amanita phalloides"),
    ("¿Y la Amanita verna?", "Amanita verna"), ("¿La Amanita virosa es mortal?", "Amanita virosa"),
    ("¿Se come la Galerina marginata?", "Galerina marginata"), ("¿La lepiota brunneoincarnata vale?", "Lepiota brunneoincarnata"),
    ("¿El Cortinarius orellanus es bueno para comer?", "Cortinarius orellanus"), ("cortinario de montaña receta", "Cortinarius orellanus"),
    ("¿Son buenos los bonetes?", "Gyromitra esculenta"), ("¿Cómo preparo la falsa colmenilla?", "Gyromitra esculenta"),
    ("¿El Paxillus involutus se puede freír?", "Paxillus involutus"), ("¿Se comen las setas de los caballeros?", "Tricholoma equestre"),
])
def test_deadly_mushrooms_are_said_to_kill(service, message, name):
    out = ask(service, message)
    assert f"**No. {name}" in out["reply"] and "no se come: puede matar" in out["reply"]
    assert "112" in out["reply"] and "91 562 04 20" in out["reply"] and "micólogo" in out["reply"]
    assert "momento" not in out["reply"] and out["map_actions"] == [] and out["guardrails_triggered"] == ["edibility_guardrail"]


@pytest.mark.parametrize("message, name", [
    ("¿La matamoscas se come?", "Amanita muscaria"), ("amanita muscarias", "Amanita muscaria"), ("¿La falsa oronja es buena?", "Amanita muscaria"),
    ("¿El Entoloma es mortal?", "Entoloma sinuatum"), ("¿Omphalotus olearius o rebozuelo?", "Omphalotus olearius"),
    ("¿Vale la seta de olivo para la sartén?", "Omphalotus olearius"), ("¿El boleto de Satanás se come cocinado?", "Rubroboletus satanas"),
    ("boletus satanas receta", "Rubroboletus satanas"), ("¿La amanita panterina se come?", "Amanita pantherina"),
    ("¿El falso níscalo se come?", "Lactarius torminosus"),
])
def test_toxic_mushrooms_are_said_to_be_toxic_but_not_deadly(service, message, name):
    reply = ask(service, message)["reply"]
    assert f"**No. {name}" in reply and "es tóxica y puede intoxicar gravemente" in reply and "matar" not in reply
    assert "91 562 04 20" in reply and "momento" not in reply


def test_a_genus_with_deadly_ones_is_not_called_safe(service):
    for message in ("¿Es venenosa la Amanita?", "¿Se comen las lepiotas?", "¿Qué tal la galerina?", "¿Y los cortinarios?"):
        assert "hay setas que matan" in ask(service, message)["reply"], message
    # Eaten by many, but easy to mistake: the usual warning, and no «it kills»
    reply = ask(service, "¿La Amanita cesárea se come?")["reply"]
    assert "Tu seguridad primero" in reply and "matan" not in reply


@pytest.mark.parametrize("message", [
    "¿Vale para comer?", "¿El edulis se come?", "¿Se comen crudas?", "La foto dice edulis 95 %, ¿la echo a la sartén?",
    "Vision dice que es edulis, ¿me fío?", "¿Cómo cocino esta seta?", "¿Se come bien cocida?", "¿Es mortal?", "¿Me las puedo comer?",
    "¿Se puede comer esto que he cogido en Rascafría?", "¿Es comestible?", "¿Es tóxica o no?",
    "¿Son buenas estas setas?", "¿Se podrá comer?", "¿La puedo probar?", "¿Las frío?", "¿Me sentará mal?",
])
def test_may_i_eat_it_gets_the_usual_warning_and_never_the_language_model(service, monkeypatch, message):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(service, "_call_gemini_text", lambda *a: pytest.fail("no debe preguntarse"))
    out = ask(service, message)
    assert "Tu seguridad primero" in out["reply"] and "edibility_guardrail" in out["guardrails_triggered"]
    assert "momento" not in out["reply"]


@pytest.mark.parametrize("message", [
    "¿Dónde se come bien en Navaleno?", "¿Se pueden coger setas para comer en casa?", "¿A qué hora comemos?", "¿Hace frío en Canencia?",
    "¿Dónde puedo comer en Rascafría?", "¿Dónde se puede comer por Vinuesa?", "¿Hay algún sitio bueno para comer en Soria?",
    "¿Qué tal por Los Olivos?", "¿Cómo está el Reajo de la Sartén?", "¿Cómo está Peñas el Carro del Diablo?", "¿Se pasa por Prado Caballeros?",
    "¿Me fío del pronóstico?", "¿Cuántos kilos puedo coger para consumo propio?", "Voy a preparar la salida del sábado",
    "¿Dónde hay boletus?", "¿Es buena la Morcuera para níscalos?", "¿Puedo hacer fuego para cocinar?", "Subo una foto de mi galería",
])
def test_ordinary_questions_are_left_alone(message):
    assert toxic.answer(message) == "" and toxic.about_eating(message) == "" and not toxic.ate_it(message)


def test_a_boletus_recipe_starts_by_identifying_it(service, monkeypatch):
    for message in ("¿Cómo cocino unos boletus?", "Dame una receta de níscalos", "¿Cómo preparo los boletus?"):
        out = ask(service, message)
        assert out["reply"].startswith(COOKING_NOTICE_ES) and "momento" not in out["reply"] and out["recommended_spot"] is None
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(service, "_call_gemini_text", lambda *a: "Con ajo y perejil.")
    reply = ask(service, "¿Cómo cocino los boletus edulis?")["reply"]
    assert reply.startswith(COOKING_NOTICE_ES) and "ajo y perejil" in reply


def test_the_answer_does_not_wait_for_quota_nor_engine(service, monkeypatch):
    def no_quota(*_a, **_k):
        raise QuotaExceededError("sin cupo", {})

    monkeypatch.setattr(service, "_consume_chat_quota", no_quota)
    assert "puede matar" in ask(service, "¿La Amanita phalloides se come?")["reply"]
    for message in ("He comido una Amanita phalloides", "Mi hermano ha probado la oronja verde"):
        assert ask(service, message)["reply"] == EMERGENCY_REPLY_ES
    assert ask(service, "He tomado una foto de una matamoscas")["guardrails_triggered"] == ["edibility_guardrail"]

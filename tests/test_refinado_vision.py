"""What people read about poisonous mushrooms, what a photo keeps, and what a saved spot changes."""

import io
import json
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageFile
import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.config import PROJECT_ROOT, load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.recolector import toxic
from boletus_madrid.recolector.service import (
    COOKING_NOTICE_ES, EMERGENCY_REPLY_ES, VISION_WARNING_ES, QuotaExceededError, RecolectorService, VisionUnavailable,
)
from boletus_madrid.vision import IBERIAN_CLASSES, loader
from boletus_madrid.vision.server import create_vision_app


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


# ------------------------------------------------------------------ 2, 3, 5, 6 and 11. photos
SLUGS = [c["slug"] for c in IBERIAN_CLASSES]
WEB = PROJECT_ROOT / "web"


def photo(fmt="PNG", size=(64, 48), **save):
    buf = io.BytesIO()
    Image.new("RGB", size, (120, 80, 40)).save(buf, fmt, **save)
    return buf.getvalue()


def scores(**given):
    rest = (1.0 - sum(given.values())) / (len(SLUGS) - len(given))
    return np.array([given.get(s, rest) for s in SLUGS])


def analyze(service, monkeypatch, probs, data=None, tau=0.08):
    monkeypatch.setattr(service, "_predict_via_vision_service", lambda image: (probs, np.zeros(len(probs)), "v2.0", tau))
    return service.analyze_photo(data or photo())


def test_another_mushroom_is_dangerous_until_proven_otherwise(service, monkeypatch):
    out = analyze(service, monkeypatch, scores(otra_especie_no_boletus=0.96, boletus_edulis=0.02, imleria_badia=0.015))
    assert out["top_prediction"]["is_dangerous"] and out["safety_alert"] and out["warning"].startswith("Puede ser una seta peligrosa que Vision no conoce.")
    # An edible one in front does not hide that it may be something else
    out = analyze(service, monkeypatch, scores(boletus_edulis=0.58, otra_especie_no_boletus=0.41))
    assert out["safety_alert"] and "seta peligrosa que Vision no conoce" in out["warning"]
    out = analyze(service, monkeypatch, scores(boletus_edulis=0.97, boletus_aereus=0.02, boletus_pinophilus=0.005))
    assert "no conoce" not in out["warning"] and out["warning"].endswith(VISION_WARNING_ES)


def test_the_phone_does_not_paint_the_unknown_ones_green():
    screen = (PROJECT_ROOT / "mobile/src/screens/RecolectorScreen.tsx").read_text(encoding="utf-8")
    assert 'candidate.category === "non_boletus"' in screen and "if (isRiskyCandidate(candidate)) return LIGHT_THEME.danger;" in screen


def test_the_warning_is_kept_with_the_photo(service, monkeypatch):
    out = analyze(service, monkeypatch, scores(rubroboletus_satanas=0.9))
    saved = service.account_store.get_user()["vision_images"][0]
    assert saved["id"] == out["saved_image_id"] and saved["warning"] == out["warning"] and "tóxica" in saved["warning"]


@pytest.mark.skipif(shutil.which("node") is None, reason="hace falta node")
def test_the_account_page_shows_this_photo_and_its_warning():
    page = (WEB / "cuenta.html").read_text(encoding="utf-8")
    code = page[page.index("let currentDetailImageId = null;"):page.index("function closeImageDetailModal()")]
    script = """
const els = {}; const el = (id) => els[id] || (els[id] = { style: {}, classList: { add() {} } });
const document = { getElementById: el }, localStorage = { getItem() { return null; }, setItem() {} };
const FormData = class { append() {} }, esc = String, accountData = {}, toasts = [];
const toastIn = (id, text) => toasts.push(text), applyAccountState = () => {};
URL.createObjectURL = () => "blob:nueva";
const old = { id: "img-1", image_url: "/vieja", top_candidates: [{ scientific_name: "Boletus edulis", confidence_pct: 95 }] };
const answer = { warning: "Puede ser una especie tóxica.", saved_image_id: null, image_url: null,
  top_candidates: [{ scientific_name: "Rubroboletus satanas", confidence_pct: 93, is_dangerous: true }] };
const fetch = async (url) => ({ ok: true, json: async () => (url.includes("vision") ? answer : { vision_images: [old] }) });
""" + code + """
analyzeCuentaVisionPhoto({}).then(() => {
  const shown = { title: els.imageDetailTitle.textContent, src: els.imageDetailPhoto.src, list: els.imageDetailTop3.innerHTML,
    warning: els.imageDetailWarning.textContent, toasts };
  openImageDetailModal(old);
  console.log(JSON.stringify({ ...shown, oldWarning: els.imageDetailWarning.textContent }));
  process.exit(0);
});"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    shown = json.loads(out.stdout or out.stderr)
    assert shown["title"] == "Rubroboletus satanas" and shown["src"] == "blob:nueva" and "edulis" not in shown["list"]
    assert shown["warning"] == "Puede ser una especie tóxica." and "Amanitas mortales" in shown["oldWarning"]
    assert "no se ha podido guardar" in shown["toasts"][0]


def _with_place(fmt, **more):
    exif = Image.Exif()
    exif[0x010F] = "Móvil"
    exif[0x0112] = 6  # turned phone
    exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 53.0, 49.0), 3: "W", 4: (3.0, 54.0, 54.0)})
    return photo(fmt, exif=exif, **more)


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "MPO", "AVIF"])
def test_no_format_keeps_the_place_where_the_photo_was_taken(tmp_path, fmt):
    Image.init()
    if fmt not in Image.SAVE:
        pytest.skip(f"Pillow sin {fmt}")
    more = {"save_all": True, "append_images": [Image.new("RGB", (32, 24))]} if fmt == "MPO" else {}
    data = _with_place(fmt, **more)
    with Image.open(io.BytesIO(data)) as img:
        assert img.format == fmt and dict(img.getexif().get_ifd(0x8825))
    store = AccountStore(tmp_path / "a.json")
    meta = store.save_vision_image(data, "IMG_0012.jpg", {})
    permit = store.add_permit("Rascafría", document_bytes=data, document_filename="permiso.jpg", document_mime="image/jpeg")
    for info, saved in (store.get_vision_image_file(meta["id"]), store.get_permit_document(permit["id"])):
        with Image.open(io.BytesIO(saved)) as img:
            assert img.format == (fmt if fmt in ("PNG", "WEBP") else "JPEG") and not dict(img.getexif())
            assert img.size == (48, 64)
            assert (info.get("mime") or info.get("document_mime")) == Image.MIME[img.format]


def test_other_formats_become_a_plain_jpeg_and_a_damaged_photo_is_not_kept(tmp_path):
    store = AccountStore(tmp_path / "a.json")
    for data in (photo("TIFF"), photo("GIF"), photo("BMP")):
        assert store.save_vision_image(data, "foto.png", {})["mime"] == "image/jpeg"
    with pytest.raises(ValueError, match="no es una imagen válida"):
        store.save_vision_image(_with_place("JPEG", size=(900, 900))[:-400], "a.jpg", {})


def test_a_huge_photo_is_refused_before_opening_it(service, tmp_path, monkeypatch):
    huge = photo(size=(7300, 7300))  # 53 megapixels in 160 KB
    monkeypatch.setattr(ImageFile.ImageFile, "load", lambda self: pytest.fail("no debe abrirse"))
    store = AccountStore(tmp_path / "b.json")
    for refused in (
        lambda: service.analyze_photo(huge),
        lambda: store.save_vision_image(huge, "a.png", {}),
        lambda: store.add_permit("Rascafría", document_bytes=huge, document_filename="p.png"),
    ):
        with pytest.raises(ValueError, match="demasiado grande"):
            refused()
    client = create_vision_app(lambda img: pytest.fail("no debe mirarse"), "v2.0", "clave").test_client()
    res = client.post("/predict", data=huge, headers={"X-Boletaria-Vision-Key": "clave"})
    assert res.status_code == 400 and "demasiado grande" in res.get_json()["error"]


def test_without_vision_the_photo_is_not_even_opened(service, monkeypatch):
    monkeypatch.delenv("BOLETARIA_VISION_URL", raising=False)
    monkeypatch.setattr(ImageFile.ImageFile, "load", lambda self: pytest.fail("no debe abrirse"))
    with pytest.raises(VisionUnavailable):
        service.analyze_photo(photo("JPEG"))


def test_vision_refuses_a_model_with_the_species_in_another_order(service, monkeypatch, caplog):
    classes = [dict(c) for c in IBERIAN_CLASSES]
    loader.check_classes({"iberian_classes": classes})
    with pytest.raises(RuntimeError):
        loader.check_classes({"iberian_classes": [classes[4], *classes[1:4], classes[0], *classes[5:]]})
    loader.check_classes({})
    assert "no se puede comprobar" in caplog.text
    # A threshold out of range would switch the toxic veto off
    out = analyze(service, monkeypatch, scores(boletus_edulis=0.55, rubroboletus_satanas=0.44), tau=0.99)
    assert out["safety_veto_triggered"] and out["safety_gate_tau"] == 0.08
    assert [loader.usable_tau(x) for x in (0.0, 0.009, 0.01, 0.5, 0.51, "x", None, float("nan"))] == [None, None, 0.01, 0.5, None, None, None, None]


@pytest.mark.parametrize("probs", [[3.0, 2.9] + [0.1] * 9, [-0.1, 1.1] + [0.0] * 9])
def test_an_answer_that_is_not_probabilities_is_no_answer(service, monkeypatch, probs):
    monkeypatch.setenv("BOLETARIA_VISION_URL", "http://vision.invalid")
    body = json.dumps({"probs": probs, "std_probs": [0.0] * 11, "model_version": "v2.0"}).encode()
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.BytesIO(body))
    with pytest.raises(VisionUnavailable):
        service.analyze_photo(photo())

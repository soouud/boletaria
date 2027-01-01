"""What people read about poisonous mushrooms, what a photo keeps, and what a saved spot changes."""

from datetime import date, timedelta
import io
import json
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageFile
import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.api import server
from boletus_madrid.config import PROJECT_ROOT, load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model import crowding, weekend
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import SPOT_NOTES, FindingsStore, active_findings, set_findings
from boletus_madrid.recolector import toxic
from boletus_madrid.recolector.service import (
    COOKING_NOTICE_ES, EMERGENCY_REPLY_ES, VISION_WARNING_ES, QuotaExceededError, RecolectorService, VisionUnavailable,
)
from boletus_madrid.vision import IBERIAN_CLASSES, loader
from boletus_madrid.vision.server import create_vision_app
from test_supabase_storage import _register, cloud, container, pilot_dir  # noqa: F401 (fixtures)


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
    exif[0x8825] = {1: "N", 2: (40.0, 53.0, 49.0), 3: "W", 4: (3.0, 54.0, 54.0)}
    return photo(fmt, exif=exif, **more)


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "MPO", "AVIF"])
def test_no_format_keeps_the_place_where_the_photo_was_taken(tmp_path, fmt):
    Image.init()
    if fmt not in Image.SAVE or (fmt == "MPO" and fmt not in Image.SAVE_ALL):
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


# ------------------------------------------------------------------ 4. the internal console
def test_the_console_shows_nobodys_spot(cloud, container, monkeypatch):
    app = container()
    ana, ana_auth, ana_uid = _register(app, "ana")
    pin = {**SPOT, "lon": -3.82321, "lat": 40.88765, "notes": "junto al arroyo", "kg": 1.5}
    assert ana.post("/api/findings", json=pin, headers=ana_auth).status_code == 201
    other, auth, _ = _register(app, "otra")
    private = ("/api/dev/users-pins", "/api/dev/pin-audit", "/api/dev/active-learning", "/api/dev/internal-pins/x")
    monkeypatch.setenv("BOLETARIA_INVESTORS_EMAILS", "otra@example.com")
    assert other.get("/dev", headers=auth).status_code == 200  # the console itself, yes
    assert [other.get(url, headers=auth).status_code for url in private[:3]] == [403] * 3
    assert other.delete(private[3], headers=auth).status_code == 403

    monkeypatch.setenv("BOLETARIA_TECH_EMAILS", "otra@example.com")
    pages = [other.get(url, headers=auth) for url in private[:2]]
    for page in pages:
        text = page.get_data(as_text=True)
        assert page.status_code == 200 and not any(x in text for x in ("40.88", "-3.82", "arroyo", ana_uid))
    seen, audited = pages[0].get_json()["user_pins"][0], pages[1].get_json()["items"][0]
    assert (seen["lon"], seen["lat"]) == (audited["lon"], audited["lat"]) == (-3.84, 40.9)
    assert audited["static_habitat_pct"] % 10 == 0 and audited["walk_min"] % 30 == 0  # they would point at one cell


# ------------------------------------------------------------------ 7 to 10. findings
LON, LAT = -3.7937, 40.8812
TODAY = date(2026, 11, 10)
SPOT = {"species": "edulis", "lon": LON, "lat": LAT, "date": "2026-11-09", "found": True}


@pytest.fixture
def client(engine, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "today_madrid", lambda: TODAY)
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", "0")
    monkeypatch.delenv("BOLETARIA_REQUIRE_AUTH", raising=False)
    store = FindingsStore(tmp_path / "f.db")
    monkeypatch.setattr(engine, "findings_store", store)
    return server.create_app(engine=engine, findings_store=store, account_path=tmp_path / "a.json").test_client()


def pins(client):
    return client.get("/api/findings").get_json()["items"]


def diary(client):
    return client.get("/api/account").get_json()["harvests"]


def scores_at(client):
    got = client.get(f"/api/inspect?lon={LON}&lat={LAT}&species=edulis&date=2026-11-10&scenario=dry_windy").get_json()["scores"]
    return got["static_habitat_pct"], got["dynamic_fruiting_pct"]


def test_the_weekend_of_everybody_uses_nobodys_findings(client, engine, monkeypatch):
    assert client.post("/api/findings", json=SPOT).status_code == 201
    seen = []
    monkeypatch.setattr(weekend, "zone_weekend", lambda zone, eng, *_: seen.append(
        active_findings("edulis", eng.findings_store)) or {"zone_id": zone, "_pct": 1.0, "species": "edulis"})
    set_findings(None)  # what every request does first
    weekend.build_weekend({"a": engine, "b": engine}, TODAY)
    assert seen == [[], []]


def test_an_outing_cannot_be_in_the_future(client):
    for url, more in (("/api/findings", {}), ("/api/account/harvests", {"kg": 1.0})):
        res = client.post(url, json={**SPOT, **more, "date": "2026-11-11"})
        assert res.status_code == 400 and "posterior a hoy" in res.get_json()["error"]
        assert client.post(url, json={**SPOT, **more, "date": "2026-11-10"}).status_code == 201
    assert {p["date"] for p in pins(client)} == {"2026-11-10"}


@pytest.mark.parametrize("note", SPOT_NOTES)
def test_marking_a_spot_is_not_having_found_mushrooms(client, note):
    habitat, now = scores_at(client)
    # Marked while looking at the forecast: today's date, and no error in the phones already installed
    saved = client.post("/api/findings", json={**SPOT, "date": "2026-11-18", "notes": note}).get_json()
    assert saved["spot"] and saved["date"] == "2026-11-10"
    marked = scores_at(client)
    assert marked[0] > habitat and marked[1] == now  # the place goes up, but nobody has said that there are mushrooms
    model = client.get("/api/account").get_json()["private_model"]
    assert (model["total_pins"], model["found_count"], model["empty_count"]) == (1, 0, 0)
    calendar = client.get("/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year=2026&month=11").get_json()["days"]
    assert calendar[9]["date"] == "2026-11-10" and calendar[9]["has_find"] is False
    client.delete(f"/api/findings/{saved['id']}")
    client.post("/api/findings", json={**SPOT, "date": "2026-11-10"})
    assert scores_at(client) > marked and scores_at(client)[1] > now


def test_both_apps_send_the_note_that_marks_a_spot():
    assert f'notes: "{SPOT_NOTES[0]}"' in (WEB / "app.js").read_text(encoding="utf-8")
    assert f'params.notes || "{SPOT_NOTES[1]}"' in (PROJECT_ROOT / "mobile/src/api/client.ts").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="hace falta node")
def test_the_report_never_saves_a_future_day():
    code = (WEB / "app.js").read_text(encoding="utf-8")
    code = code[code.index("function lastDayFor("):code.index("async function saveAuditFindings()")]
    script = code + """
let today; const getTodayIso = () => today; const out = [];
for (const [t, m] of [["2027-02-03", 10], ["2026-11-10", 11], ["2026-11-20", 11], ["2026-11-20", 5]]) { today = t; out.push(lastDayFor(m)); }
console.log(out.join());"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.stdout.strip() == "2026-10-15,2026-11-10,2026-11-15,2026-05-15"


def test_deleting_takes_what_it_was_linked_to(client):
    # From the diary: its spot goes with it
    harvest = client.post("/api/account/harvests", json={**SPOT, "kg": 1.0}).get_json()["harvest"]
    assert diary(client)[0]["finding_id"] == pins(client)[0]["id"]
    res = client.delete(f"/api/account/harvests/{harvest['id']}").get_json()
    assert res["deleted_finding_id"] == harvest["finding_id"] and pins(client) == [] and diary(client) == []
    # From the map: the kilos stay in the diary, without the place
    pin = client.post("/api/findings", json={**SPOT, "kg": 1.2}).get_json()
    assert client.delete(f"/api/findings/{pin['id']}").status_code == 200
    left = diary(client)[0]
    assert left["kg"] == 1.2 and (left["lon"], left["lat"], left["finding_id"]) == (None, None, None)
    # And deleting the diary entry of a spot saved on the map leaves the spot
    pin = client.post("/api/findings", json={**SPOT, "kg": 2.0}).get_json()
    assert client.delete(f"/api/account/harvests/{pin['harvest_id']}").get_json()["deleted_finding_id"] is None
    assert [p["id"] for p in pins(client)] == [pin["id"]]


@pytest.mark.parametrize("wrong", [
    {"found": "false"}, {"found": 0}, {"found": None}, {"lon": float("inf")}, {"lon": float("nan")}, {"lon": 400, "lat": 95},
    {"lon": 40.9, "lat": -181}, {"lon": None}, {"date": "ayer"}, {"kg": float("nan")}, {"kg": 60},
])
def test_what_makes_no_sense_is_not_saved(client, wrong):
    res = client.post("/api/findings", data=json.dumps({**SPOT, **wrong}), content_type="application/json")
    assert res.status_code == 400 and res.get_json()["error"]
    wrong = {"sync_pin" if k == "found" else k: v for k, v in wrong.items()}
    if wrong != {"lon": None}:  # a diary entry may have no place
        res = client.post("/api/account/harvests", data=json.dumps({**SPOT, "kg": 1.0, **wrong}), content_type="application/json")
        assert res.status_code == 400
        assert diary(client) == []
    assert pins(client) == []


# ------------------------------------------------------------------ 12. holidays
def test_the_ninth_of_november_is_a_holiday_in_madrid():
    assert crowding.is_non_working(date(2027, 11, 9)) and crowding.is_non_working(date(2027, 11, 8))  # Tuesday, and the day between
    assert not crowding.is_non_working(date(2027, 11, 10))

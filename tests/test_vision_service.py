"""Photo identification: the warning always shows, and without the network the app never guesses a species."""

import io
import threading
from wsgiref.simple_server import WSGIRequestHandler, make_server

import numpy as np
from PIL import Image
import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.recolector.service import VISION_WARNING_ES, RecolectorService, VisionUnavailable
from boletus_madrid.vision import IBERIAN_CLASSES
from boletus_madrid.vision.server import create_vision_app

SLUGS = [c["slug"] for c in IBERIAN_CLASSES]


class _Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def photo(size=(64, 48)):
    buf = io.BytesIO()
    Image.new("RGB", size, (120, 80, 40)).save(buf, "PNG")
    return buf.getvalue()


def scores(**given):
    rest = (1.0 - sum(given.values())) / (len(SLUGS) - len(given))
    return [given.get(s, rest) for s in SLUGS]


@pytest.fixture
def vision(monkeypatch):
    """The real service and the real HTTP call; only the network's answer is set by each test."""
    state = {"probs": scores(boletus_edulis=0.9)}
    app = create_vision_app(lambda img: (state["probs"], [0.01] * len(state["probs"])), "v2.0", "clave")
    server = make_server("127.0.0.1", 0, app, handler_class=_Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("BOLETARIA_VISION_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("BOLETARIA_VISION_KEY", "clave")
    yield state
    server.shutdown()


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_DISABLE_VENV_VISION", "1")
    return RecolectorService(None, AccountStore(tmp_path / "a.json"), checkpoint_path=tmp_path / "no-existe.pt")


def test_every_prediction_carries_the_warning(vision, service):
    for probs, start in (
        (scores(boletus_edulis=0.97), "No decidas"),
        (scores(rubroboletus_satanas=0.9), "Puede ser una especie tóxica"),
        (scores(boletus_edulis=0.5, boletus_aereus=0.45), "No está claro"),
        (scores(otra_especie_no_boletus=0.95), None),
    ):
        vision["probs"] = probs
        out = service.analyze_photo(photo())
        assert out["warning"].endswith(VISION_WARNING_ES)
        assert start is None or out["warning"].startswith(start)
        assert out["model_version"] == "v2.0" and out["vision_backend"] == "boletaculo_vision_v2"
    saved = service.account_store.get_user()["vision_images"][0]
    assert saved["model_name"] == "Boletáculo Vision" and saved["model_version"] == "v2.0"


def test_a_suspicious_edible_is_not_the_first_result(vision, service):
    vision["probs"] = scores(boletus_edulis=0.7, rubroboletus_satanas=0.2)
    out = service.analyze_photo(photo())
    assert out["warning"].startswith("Puede ser una especie tóxica")
    assert out["safety_veto_triggered"] and out["top_prediction"]["slug"] == "rubroboletus_satanas"


@pytest.mark.parametrize("break_it", [
    lambda mp, state: mp.delenv("BOLETARIA_VISION_URL"),
    lambda mp, state: mp.setenv("BOLETARIA_VISION_URL", "http://127.0.0.1:9"),
    lambda mp, state: mp.setenv("BOLETARIA_VISION_KEY", "otra"),
    lambda mp, state: state.update(probs=[0.5, 0.5]),
    lambda mp, state: state.update(probs=[float("nan")] * len(SLUGS)),
])
def test_without_a_valid_answer_it_never_guesses(vision, service, monkeypatch, break_it):
    break_it(monkeypatch, vision)
    with pytest.raises(VisionUnavailable):
        service.analyze_photo(photo())
    # A failed attempt neither counts nor leaves the photo behind
    assert service.account_store.get_user()["vision_images"] == []
    assert service.get_quota_snapshot()["vision_scans_today"] == 0


def test_the_service_checks_the_key_and_the_file():
    client = create_vision_app(lambda img: ([1.0], [0.0]), "v2.0", "clave").test_client()
    assert client.get("/health").get_json()["safety_gate_tau"] == 0.08
    assert client.post("/predict", data=photo()).status_code == 401
    key = {"X-Boletaria-Vision-Key": "clave"}
    assert client.post("/predict", data=b"no es una foto", headers=key).status_code == 400
    assert client.post("/predict", data=b"0" * (11 * 1024 * 1024), headers=key).status_code in (400, 413)
    pred_json = client.post("/predict", data=photo(), headers=key).get_json()
    assert pred_json["probs"] == [1.0] and pred_json["safety_gate_tau"] == 0.08
    with pytest.raises(RuntimeError):
        create_vision_app(lambda img: ([1.0], [0.0]), "v2.0", "")

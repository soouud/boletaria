"""Boletáculo Vision as its own small web service.

PyTorch and the weights need several times the memory of the map, so they run apart and switch off when nobody sends
photos. The main app calls it at BOLETARIA_VISION_URL. The service stores nothing.
"""

import hmac
import io
import os
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Flask, jsonify, request
from PIL import Image, ImageOps

MAX_BYTES = 10 * 1024 * 1024
MC_PASSES = 20
Predict = Callable[[Image.Image], Tuple[List[float], List[float]]]


def create_vision_app(
    predict: Predict,
    model_version: str,
    key: str,
    safety_gate_tau: Optional[float] = None,
) -> Flask:
    if not key:
        raise RuntimeError("Falta BOLETARIA_VISION_KEY: sin clave, cualquiera podría usar el servicio.")
    tau = (
        round(float(safety_gate_tau), 4)
        if safety_gate_tau is not None
        else (0.08 if str(model_version).startswith("v2") else 0.15)
    )
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
    one_at_a_time = threading.Lock()  # PyTorch already uses every core for a single photo

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "model_version": model_version, "safety_gate_tau": tau})

    @app.route("/predict", methods=["POST"])
    def predict_photo():
        if not hmac.compare_digest(request.headers.get("X-Boletaria-Vision-Key", "").encode(), key.encode()):
            return jsonify({"error": "Clave incorrecta."}), 401
        try:
            with Image.open(io.BytesIO(request.get_data())) as raw:
                photo = ImageOps.exif_transpose(raw).convert("RGB")
        except Exception:
            return jsonify({"error": "El archivo no es una imagen válida."}), 400
        with one_at_a_time:
            probs, std = predict(photo)
        return jsonify({
            "probs": probs,
            "std_probs": std,
            "model_version": model_version,
            "safety_gate_tau": tau,
        })

    return app


def load_predictor(checkpoint: Path) -> Tuple[Predict, str, float]:
    """Real network: FungiTastic base plus the Iberian adapter saved in the checkpoint."""
    import torch

    from .loader import load_bundle

    model, head, transform, version = load_bundle(checkpoint)
    tau = float(getattr(head, "safety_gate_tau", 0.08 if version.startswith("v2") else 0.15))

    def predict(photo: Image.Image) -> Tuple[List[float], List[float]]:
        with torch.no_grad():
            feats = model.forward_head(model.forward_features(transform(photo).unsqueeze(0)), pre_logits=True)
            mean, std = head.predict_mc_probs(feats, mc_passes=MC_PASSES)
        return mean[0].tolist(), std[0].tolist()

    return predict, version, tau


def app_from_env() -> Flask:
    predict, version, tau = load_predictor(Path(os.environ["BOLETARIA_VISION_CHECKPOINT"]))
    return create_vision_app(predict, version, os.environ.get("BOLETARIA_VISION_KEY", ""), safety_gate_tau=tau)

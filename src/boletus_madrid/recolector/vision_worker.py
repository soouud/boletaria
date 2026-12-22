"""Persistent JSON-lines inference worker for Boletáculo Vision v1.0 (.venv-cv runtime).

Runs inside the project's PyTorch/timm virtualenv (`.venv-cv/bin/python`) so the main web
process can serve real neural predictions with zero cold-start penalty across requests.
"""

from __future__ import annotations

import base64
import io
import json
import os
from pathlib import Path
import sys

# Must be set BEFORE importing timm / huggingface_hub so cached weights load offline.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from PIL import Image, ImageOps
import torch
import timm

from boletus_madrid.vision.boletaculo_vision import DEFAULT_BASE_REPO, IBERIAN_CLASSES, build_torch_components


DEFAULT_CKPT = Path(__file__).resolve().parents[3] / "data" / "models" / "boletaculo_vision_v2.0.pt"
if not DEFAULT_CKPT.exists():
    DEFAULT_CKPT = Path(__file__).resolve().parents[3] / "data" / "models" / "boletaculo_vision_v1.0.pt"


def _load_bundle(checkpoint_path: Path):
    local_hf = checkpoint_path.parent / "hf_cache"
    if local_hf.exists():
        os.environ.setdefault("HF_HUB_CACHE", str(local_hf))
    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    model = timm.create_model(f"hf-hub:{DEFAULT_BASE_REPO}", pretrained=True).eval()
    if "stage3_state_dict" in ckpt:
        model.stages[-1].load_state_dict(ckpt["stage3_state_dict"])
    data_cfg = timm.data.resolve_model_data_config(model)
    tf_eval = timm.data.create_transform(**data_cfg, is_training=False)

    comps = build_torch_components()
    head = comps["IberianAdapterHead"](
        embed_dim=1024,
        num_classes=len(IBERIAN_CLASSES),
        dropout_p=0.30,
    )
    head.load_state_dict(ckpt["adapter_state_dict"])
    head.eval()
    return model, head, tf_eval


def main() -> int:
    ckpt_arg = sys.argv[1] if len(sys.argv) > 1 else str(DEFAULT_CKPT)
    checkpoint_path = Path(ckpt_arg)
    if not checkpoint_path.exists():
        print(json.dumps({"status": "error", "error": f"Checkpoint not found: {checkpoint_path}"}), flush=True)
        return 1

    try:
        model, head, tf_eval = _load_bundle(checkpoint_path)
    except Exception as exc:
        print(json.dumps({"status": "error", "error": f"Failed to load vision model: {exc}"}), flush=True)
        return 1

    print(json.dumps({"status": "ready", "backend": "boletaculo_vision_v1"}), flush=True)

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if req.get("cmd") == "quit":
                break
            img_b64 = req.get("image_b64") or ""
            mc_passes = max(1, min(30, int(req.get("mc_passes", 10))))
            img_bytes = base64.b64decode(img_b64)
            with Image.open(io.BytesIO(img_bytes)) as raw_img:
                img_rgb = ImageOps.exif_transpose(raw_img).convert("RGB")
            x = tf_eval(img_rgb).unsqueeze(0)
            with torch.no_grad():
                fm = model.forward_features(x)
                feats = model.forward_head(fm, pre_logits=True)
                mean_p, std_p = head.predict_mc_probs(feats, mc_passes=mc_passes)
            probs = [float(v) for v in mean_p[0].cpu().numpy().tolist()]
            std_probs = [float(v) for v in std_p[0].cpu().numpy().tolist()]
            print(json.dumps({"status": "ok", "probs": probs, "std_probs": std_probs}), flush=True)
        except Exception as exc:
            print(json.dumps({"status": "error", "error": str(exc)}), flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

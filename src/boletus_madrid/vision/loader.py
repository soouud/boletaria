"""Load the Vision network from a checkpoint. PyTorch and timm are only imported when it is called."""

import os
from pathlib import Path
from typing import Any, Tuple

from .boletaculo_vision import DEFAULT_BASE_REPO, IBERIAN_CLASSES, build_torch_components


def resolve_safety_gate_tau(ckpt: Any, version: str) -> float:
    """Return calibrated toxic-veto threshold from checkpoint (0.08 for v2, 0.15 for v1)."""
    raw = ckpt.get("safety_gate_tau") if isinstance(ckpt, dict) else None
    if raw is not None:
        try:
            val = float(raw)
            if 0.01 <= val <= 0.50:
                return round(val, 4)
        except (TypeError, ValueError):
            pass
    return 0.08 if str(version).startswith("v2") else 0.15


def load_bundle(checkpoint_path: Path) -> Tuple[Any, Any, Any, str]:
    """(base network, Iberian adapter with `.safety_gate_tau`, image transform, version)"""
    local_hf = checkpoint_path.parent / "hf_cache"
    if local_hf.exists():
        os.environ.setdefault("HF_HUB_CACHE", str(local_hf))
    import timm
    import torch

    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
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
    # Training scripts wrote "v1.0" inside v2.0 checkpoints, so a v2.0 filename takes precedence
    if "v2.0" in checkpoint_path.name:
        version = "v2.0"
    else:
        version = str(ckpt.get("model_version") or "v1.0")
    head.safety_gate_tau = resolve_safety_gate_tau(ckpt, version)
    return model, head, tf_eval, version

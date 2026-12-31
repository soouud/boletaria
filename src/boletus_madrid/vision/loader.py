"""Load the Vision network from a checkpoint. PyTorch and timm are only imported when it is called."""

import logging
import os
from pathlib import Path
from typing import Any, Optional, Tuple

from .boletaculo_vision import DEFAULT_BASE_REPO, IBERIAN_CLASSES, build_torch_components


logger = logging.getLogger("boletus_madrid.vision")


def usable_tau(raw: Any) -> Optional[float]:
    """A threshold outside this range would switch the toxic veto off, or trigger it always."""
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return round(val, 4) if 0.01 <= val <= 0.50 else None


def check_classes(ckpt: Any) -> None:
    """The network answers by position: in another order, a toxic species would come out with the name of an edible one."""
    trained = ckpt.get("iberian_classes") if isinstance(ckpt, dict) else None
    if not trained:
        logger.warning("El modelo de Vision no dice con qué orden de especies se entrenó: no se puede comprobar.")
        return
    slugs = [c.get("slug") if isinstance(c, dict) else str(c) for c in trained]
    if slugs != [c["slug"] for c in IBERIAN_CLASSES]:
        raise RuntimeError("El modelo de Vision se entrenó con otras especies, o en otro orden.")


def resolve_safety_gate_tau(ckpt: Any, version: str) -> float:
    """Return calibrated toxic-veto threshold from checkpoint (0.08 for v2, 0.15 for v1)."""
    raw = ckpt.get("safety_gate_tau") if isinstance(ckpt, dict) else None
    return usable_tau(raw) or (0.08 if str(version).startswith("v2") else 0.15)


def load_bundle(checkpoint_path: Path) -> Tuple[Any, Any, Any, str]:
    """(base network, Iberian adapter with `.safety_gate_tau`, image transform, version)"""
    local_hf = checkpoint_path.parent / "hf_cache"
    if local_hf.exists():
        os.environ.setdefault("HF_HUB_CACHE", str(local_hf))
    import timm
    import torch

    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    check_classes(ckpt)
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

"""Load the Vision network from a checkpoint. PyTorch and timm are only imported when it is called."""

import os
from pathlib import Path
from typing import Any, Tuple

from .boletaculo_vision import DEFAULT_BASE_REPO, IBERIAN_CLASSES, build_torch_components


def load_bundle(checkpoint_path: Path) -> Tuple[Any, Any, Any, str]:
    """(base network, Iberian adapter, image transform, version)"""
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
    # Training writes "v1.0" inside every checkpoint, so the file name is the one that tells versions apart
    version = str(ckpt.get("model_version") or ("v2.0" if "v2.0" in checkpoint_path.name else "v1.0"))
    return model, head, tf_eval, version

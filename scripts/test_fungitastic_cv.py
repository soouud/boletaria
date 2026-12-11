#!/usr/bin/env python3
"""Benchmark real local inference of FungiTastic Vision model with full species & toxicity labels."""

import argparse
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
from typing import Dict, List, Optional

if "--offline" in sys.argv:
    os.environ["HF_HUB_OFFLINE"] = "1"

from huggingface_hub import hf_hub_download, list_repo_files
from PIL import Image
import timm
import torch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE = PROJECT_ROOT / "web" / "images" / "mockups" / "boletus_field_photo.png"
DEFAULT_REPO = "BVRA/convnext_base.in1k_ft_fungitastic_224"
DEFAULT_LABELS = PROJECT_ROOT / "data" / "models" / "fungitastic_2829_labels.json"
DEFAULT_OUT = PROJECT_ROOT / "data" / "validation" / "fungitastic_cv_benchmark.json"


def _resolve_metadata(repo_id: str, model, labels_path: Path) -> List[Dict[str, object]]:
    """Resolve class index -> {species, scientific_name, genus, poisonous} metadata list."""
    if labels_path.exists():
        raw = json.loads(labels_path.read_text(encoding="utf-8"))
        max_k = max(int(k) for k in raw.keys())
        meta = [
            {
                "species": f"class_{i}",
                "scientific_name": "",
                "genus": "",
                "poisonous": False,
            }
            for i in range(max_k + 1)
        ]
        for k_str, entry in raw.items():
            idx = int(k_str)
            meta[idx] = {
                "species": str(entry.get("species") or f"class_{idx}"),
                "scientific_name": str(entry.get("scientific_name") or ""),
                "genus": str(entry.get("genus") or ""),
                "poisonous": bool(entry.get("poisonous", False)),
            }
        return meta

    cfg_labels = getattr(model, "pretrained_cfg", {}) or {}
    if isinstance(cfg_labels.get("label_names"), list) and cfg_labels["label_names"]:
        return [{"species": str(x), "scientific_name": "", "genus": "", "poisonous": False} for x in cfg_labels["label_names"]]

    try:
        cfg_path = hf_hub_download(repo_id=repo_id, filename="config.json", local_files_only=True)
        cfg = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
        if isinstance(cfg.get("label_names"), list) and cfg["label_names"]:
            return [{"species": str(x), "scientific_name": "", "genus": "", "poisonous": False} for x in cfg["label_names"]]
        if isinstance(cfg.get("id2label"), dict) and cfg["id2label"]:
            pairs = sorted(((int(k), str(v)) for k, v in cfg["id2label"].items()), key=lambda x: x[0])
            return [{"species": v, "scientific_name": "", "genus": "", "poisonous": False} for _, v in pairs]
    except Exception:
        pass

    return []


def _get_weights_size_mb(repo_id: str) -> Optional[float]:
    """Return cached weights size in MB if found in HuggingFace cache."""
    for fname in ("model.safetensors", "pytorch_model.bin"):
        try:
            p = Path(hf_hub_download(repo_id=repo_id, filename=fname, local_files_only=True))
            if p.exists():
                return round(p.stat().st_size / (1024.0 * 1024.0), 1)
        except Exception:
            continue
    return None


def main():
    parser = argparse.ArgumentParser(description="Benchmark local FungiTastic CV inference.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="Hugging Face BVRA model repo ID.")
    parser.add_argument("--image", default=str(DEFAULT_IMAGE), help="Path to field mushroom photo.")
    parser.add_argument("--labels", default=str(DEFAULT_LABELS), help="Path to extracted label dictionary JSON.")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output JSON benchmark path.")
    parser.add_argument("--offline", action="store_true", help="Force HuggingFace Hub offline cache mode.")
    args = parser.parse_args()

    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"

    img_path = Path(args.image)
    if not img_path.exists():
        raise FileNotFoundError(f"Input image not found: {img_path}")

    device = "mps" if (hasattr(torch.backends, "mps") and torch.backends.mps.is_available()) else "cpu"

    t_load0 = time.perf_counter()
    model = timm.create_model(f"hf-hub:{args.repo}", pretrained=True)
    model.eval()
    model.to(device)
    load_s = time.perf_counter() - t_load0

    meta = _resolve_metadata(args.repo, model, Path(args.labels))
    weights_mb = _get_weights_size_mb(args.repo)

    data_config = timm.data.resolve_model_data_config(model)
    transform = timm.data.create_transform(**data_config, is_training=False)

    img = Image.open(img_path).convert("RGB")
    x = transform(img).unsqueeze(0).to(device)

    with torch.no_grad():
        t0 = time.perf_counter()
        out = model(x)
        if device == "mps":
            torch.mps.synchronize()
        cold_ms = (time.perf_counter() - t0) * 1000.0

        warm_times = []
        for _ in range(3):
            tw0 = time.perf_counter()
            out = model(x)
            if device == "mps":
                torch.mps.synchronize()
            warm_times.append((time.perf_counter() - tw0) * 1000.0)

    probs = torch.nn.functional.softmax(out[0].cpu(), dim=0)
    num_classes = int(probs.shape[0])
    num_params_m = round(sum(p.numel() for p in model.parameters()) / 1e6, 2)

    top_k_vals, top_k_idxs = torch.topk(probs, k=min(10, num_classes))
    top10 = []
    for p_val, c_idx in zip(top_k_vals.tolist(), top_k_idxs.tolist()):
        info = meta[c_idx] if c_idx < len(meta) else {"species": f"class_{c_idx}", "poisonous": False, "scientific_name": ""}
        top10.append({
            "class_idx": int(c_idx),
            "species": info["species"],
            "scientific_name": info["scientific_name"],
            "poisonous": bool(info["poisonous"]),
            "prob_pct": round(float(p_val) * 100.0, 2),
        })

    poisonous_total_pct = None
    targets = {}
    if meta and len(meta) >= num_classes:
        poison_probs = [float(probs[i]) for i in range(num_classes) if meta[i]["poisonous"]]
        poisonous_total_pct = round(sum(poison_probs) * 100.0, 4)

        lower_labels = [m["species"].lower() for m in meta[:num_classes]]
        for key in (
            "boletus edulis",
            "boletus pinophilus",
            "boletus reticulatus",
            "caloboletus calopus",
            "rubroboletus satanas",
            "rubroboletus legaliae",
            "tylopilus felleus",
            "amanita phalloides",
        ):
            matched = [float(probs[i]) for i, lbl in enumerate(lower_labels) if key in lbl]
            targets[key] = round(sum(matched) * 100.0, 4)

    rss_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_rss_mb = round(rss_bytes / (1024.0 * 1024.0), 1)

    report = {
        "repo_id": args.repo,
        "image": str(img_path),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "timm_version": timm.__version__,
        "device": device,
        "num_params_millions": num_params_m,
        "num_classes": num_classes,
        "labels_resolved": bool(meta),
        "weights_size_mb": weights_mb,
        "load_time_s": round(load_s, 2),
        "cold_inference_ms": round(cold_ms, 1),
        "warm_mean_ms": round(sum(warm_times) / len(warm_times), 1),
        "peak_rss_mb": peak_rss_mb,
        "poisonous_total_prob_pct": poisonous_total_pct,
        "top10": top10,
        "target_groups_pct": targets,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Train Boletáculo Vision v1.0 on Iberian Boletus classes while auditing & preventing forgetting.

Supports two anti-forgetting modes on BVRA/convnext_base.in1k_ft_fungitastic_224:
  1. `head-only` (default): trains IberianAdapterHead + Temperature Scaling over frozen
     1024-D ConvNeXt-Base features. Mathematically guarantees 0.0% forgetting on 2,829 classes.
  2. `dual-l2sp`: Stage 1 warmup + Stage 2 unfreezing of `stages.3` with L2-SP weight anchoring
     and KL knowledge-distillation retention on the 2,829-class head (recommended on Apple M1 MPS).
"""

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True

if "--offline" in sys.argv:
    os.environ["HF_HUB_OFFLINE"] = "1"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.vision import (
    DEFAULT_BASE_REPO,
    IBERIAN_CLASSES,
    build_torch_components,
    evaluate_iberian_metrics,
)

DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "raw" / "iberian_boletus_cv"
DEFAULT_LABELS_JSON = PROJECT_ROOT / "data" / "models" / "fungitastic_2829_labels.json"
DEFAULT_CKPT_OUT = PROJECT_ROOT / "data" / "models" / "boletaculo_vision_v1.0.pt"
DEFAULT_REPORT_OUT = PROJECT_ROOT / "data" / "validation" / "boletaculo_vision_v1_report.json"


def _select_device(requested: str) -> str:
    import torch

    if requested != "auto":
        return requested
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


def _warn_if_rosetta_on_apple_silicon(device: str) -> None:
    if device == "cpu" and sys.platform == "darwin" and platform.machine() == "x86_64":
        try:
            brand = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        except Exception:
            brand = ""
        if "Apple" in brand:
            print(
                "[NOTE] Estás ejecutando Python x86_64 bajo Rosetta en un Mac Apple Silicon ("
                f"{brand}). Para activar GPU Metal (mps) 5–10x más rápido, usa Python arm64 nativo:\n"
                "  CONDA_SUBDIR=osx-arm64 conda create -n boletaria-cv-arm64 python=3.11 pytorch torchvision timm huggingface_hub requests pillow -c pytorch -c conda-forge"
            )


def _extract_penultimate_and_logits(model, x_tensor):
    """Return (1024-D penultimate features, 2829-D FungiTastic logits)."""
    feats_map = model.forward_features(x_tensor)
    pre_logits = model.forward_head(feats_map, pre_logits=True)
    logits_2829 = model.head.fc(pre_logits)
    return pre_logits, logits_2829


def _build_base_class_index_map(labels_json: Path, class_specs: List[Dict[str, Any]]) -> Dict[int, int]:
    """Map FungiTastic 2829 class index -> Iberian class index where taxon matches."""
    if not labels_json.exists():
        return {}
    raw = json.loads(labels_json.read_text(encoding="utf-8"))
    by_name: Dict[str, int] = {}
    for k_str, entry in raw.items():
        sp_name = str(entry.get("species") or "").strip().lower()
        if sp_name:
            by_name[sp_name] = int(k_str)

    mapping: Dict[int, int] = {}
    for ib_idx, sp in enumerate(class_specs):
        for q in sp.get("query_taxa", []):
            ft_idx = by_name.get(q.lower())
            if ft_idx is not None:
                mapping[ft_idx] = ib_idx
    return mapping


def _eval_zero_shot_baseline(base_logits_test, y_test: List[int], labels_json: Path, class_specs: List[Dict[str, Any]]) -> Dict[str, Any]:
    import torch
    import torch.nn.functional as F

    ft_to_ib = _build_base_class_index_map(labels_json, class_specs)
    probs_2829 = F.softmax(base_logits_test.float(), dim=-1).numpy()
    other_idx = len(class_specs) - 1
    n = len(y_test)
    ib_probs = np.zeros((n, len(class_specs)), dtype=np.float64)
    for row_i in range(n):
        mapped_sum = 0.0
        for ft_idx, ib_idx in ft_to_ib.items():
            if ft_idx < probs_2829.shape[1]:
                p = float(probs_2829[row_i, ft_idx])
                ib_probs[row_i, ib_idx] += p
                mapped_sum += p
        ib_probs[row_i, other_idx] += max(0.0, 1.0 - mapped_sum)
        row_s = float(np.sum(ib_probs[row_i]))
        if row_s > 0:
            ib_probs[row_i] /= row_s
    return evaluate_iberian_metrics(y_test, ib_probs, class_specs=class_specs)


def _extract_split_cache(
    model,
    records: List[Dict[str, Any]],
    slug_to_idx: Dict[str, int],
    data_dir: Path,
    transform_eval,
    transform_aug,
    device: str,
    aug_repeats: int = 1,
    batch_size: int = 16,
):
    import torch

    feats_list = []
    logits_list = []
    labels_list: List[int] = []
    obs_ids: List[str] = []

    model.eval()
    total_passes = max(1, aug_repeats)
    total_target = len(records) * total_passes
    processed = 0
    t_ext = time.time()
    for pass_idx in range(total_passes):
        tf = transform_eval if pass_idx == 0 else transform_aug
        batch_imgs = []
        batch_labels = []
        batch_obs = []
        for rec in records:
            img_path = data_dir / rec["path"]
            if not img_path.exists():
                continue
            try:
                with Image.open(img_path) as pil:
                    rgb = pil.convert("RGB")
                    batch_imgs.append(tf(rgb))
            except Exception:
                continue
            batch_labels.append(slug_to_idx.get(rec["label"], -1))
            batch_obs.append(str(rec.get("observation_id", "")))

            if len(batch_imgs) >= batch_size:
                xb = torch.stack(batch_imgs, dim=0).to(device)
                with torch.no_grad():
                    fb, lb = _extract_penultimate_and_logits(model, xb)
                feats_list.append(fb.cpu())
                logits_list.append(lb.cpu())
                labels_list.extend(batch_labels)
                obs_ids.extend(batch_obs)
                processed += len(batch_imgs)
                batch_imgs, batch_labels, batch_obs = [], [], []
                if total_target >= 1000 and (processed % (batch_size * 40) == 0 or processed == total_target):
                    rate = processed / max(0.1, time.time() - t_ext)
                    print(
                        f"        [extract] {processed}/{total_target} imgs ({100.0 * processed / max(1, total_target):.1f}%) | {rate:.1f} img/s",
                        flush=True,
                    )

        if batch_imgs:
            xb = torch.stack(batch_imgs, dim=0).to(device)
            with torch.no_grad():
                fb, lb = _extract_penultimate_and_logits(model, xb)
            feats_list.append(fb.cpu())
            logits_list.append(lb.cpu())
            labels_list.extend(batch_labels)
            obs_ids.extend(batch_obs)
            processed += len(batch_imgs)

    if not feats_list:
        return torch.empty((0, 1024)), torch.empty((0, 2829)), [], []
    return torch.cat(feats_list, dim=0), torch.cat(logits_list, dim=0), labels_list, obs_ids


def _measure_forgetting(
    model,
    retention_records: List[Dict[str, Any]],
    teacher_logits: Any,
    data_dir: Path,
    transform_eval,
    device: str,
    batch_size: int = 16,
) -> Dict[str, Any]:
    import torch
    import torch.nn.functional as F

    if len(retention_records) == 0 or teacher_logits.shape[0] == 0:
        return {"n_retention": 0, "top1_retention_match_pct": 100.0, "forgetting_delta_pct": 0.0, "mean_kl_div": 0.0}

    model.eval()
    student_logits_chunks = []
    batch_imgs = []
    for rec in retention_records:
        p = data_dir / rec["path"]
        if not p.exists():
            continue
        with Image.open(p) as pil:
            batch_imgs.append(transform_eval(pil.convert("RGB")))
        if len(batch_imgs) >= batch_size:
            xb = torch.stack(batch_imgs, dim=0).to(device)
            with torch.no_grad():
                _, lb = _extract_penultimate_and_logits(model, xb)
            student_logits_chunks.append(lb.cpu())
            batch_imgs = []
    if batch_imgs:
        xb = torch.stack(batch_imgs, dim=0).to(device)
        with torch.no_grad():
            _, lb = _extract_penultimate_and_logits(model, xb)
        student_logits_chunks.append(lb.cpu())

    student_logits = torch.cat(student_logits_chunks, dim=0)
    n = min(student_logits.shape[0], teacher_logits.shape[0])
    s_sub = student_logits[:n].float()
    t_sub = teacher_logits[:n].float()

    s_top1 = torch.argmax(s_sub, dim=-1)
    t_top1 = torch.argmax(t_sub, dim=-1)
    match_pct = float((s_top1 == t_top1).float().mean().item()) * 100.0
    kl_val = float(F.kl_div(F.log_softmax(s_sub, dim=-1), F.softmax(t_sub, dim=-1), reduction="batchmean").item())
    return {
        "n_retention": n,
        "top1_retention_match_pct": round(match_pct, 2),
        "forgetting_delta_pct": round(100.0 - match_pct, 2),
        "mean_kl_div": round(kl_val, 5),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune Boletáculo Vision v1.0 on Iberian Boletus classes.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--repo", default=DEFAULT_BASE_REPO)
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS_JSON)
    parser.add_argument("--mode", choices=("head-only", "dual-l2sp"), default="head-only")
    parser.add_argument("--device", default="auto", help="auto | mps | cuda | cpu")
    parser.add_argument("--head-epochs", type=int, default=45)
    parser.add_argument("--stage2-epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr-head", type=float, default=1e-3)
    parser.add_argument("--lr-stage3", type=float, default=3e-5)
    parser.add_argument("--l2sp-lambda", type=float, default=1e-2)
    parser.add_argument("--kd-alpha", type=float, default=0.35)
    parser.add_argument("--danger-penalty", type=float, default=5.0, help="Asymmetric penalty for dangerous->edible errors.")
    parser.add_argument("--exclude-global-classes", default="", help="Comma-separated class slugs whose region_pass=='global' records are excluded (e.g. boletus_aereus).")
    parser.add_argument("--balanced-weights", action="store_true", help="Apply inverse-frequency class weights in AsymmetricSafetyCrossEntropy.")
    parser.add_argument("--aug-repeats", type=int, default=3)
    parser.add_argument("--mc-passes", type=int, default=20)
    parser.add_argument("--abstain-threshold", type=float, default=0.55)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--ckpt-out", type=Path, default=DEFAULT_CKPT_OUT)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT_OUT)
    parser.add_argument("--export-onnx", action="store_true")
    args = parser.parse_args()

    manifest_path = args.data_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"No existe {manifest_path}. Ejecuta primero:\n"
            "  python3 scripts/download_iberian_boletus_dataset.py"
        )

    import timm
    import torch
    from torch.utils.data import DataLoader, Dataset, TensorDataset
    from torchvision import transforms

    t0 = time.time()
    torch.manual_seed(42)
    np.random.seed(42)

    device = _select_device(args.device)
    _warn_if_rosetta_on_apple_silicon(device)
    print(f"[INFO] Device: {device} | Mode: {args.mode} | Base: {args.repo}", flush=True)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_splits = manifest["splits"]
    retention_records = manifest.get("retention_anchor") or []
    slug_to_idx = {sp["slug"]: idx for idx, sp in enumerate(IBERIAN_CLASSES)}

    excl_global = {s.strip() for s in str(args.exclude_global_classes).split(",") if s.strip()}

    def _keep_rec(r: Dict[str, Any]) -> bool:
        if not (args.data_dir / r["path"]).exists():
            return False
        if excl_global and r.get("label") in excl_global and r.get("region_pass") == "global":
            return False
        return True

    splits = {
        k: [r for r in raw_splits[k] if _keep_rec(r)]
        for k in ("train", "val", "test")
    }
    if excl_global:
        dropped = {k: len(raw_splits[k]) - len(splits[k]) for k in ("train", "val", "test")}
        print(f"[INFO] Filtro geográfico activo (exclude_global={sorted(excl_global)}): descartadas {dropped}", flush=True)

    print("[1/5] Cargando backbone BVRA FungiTastic ConvNeXt-Base...", flush=True)
    base_model = timm.create_model(f"hf-hub:{args.repo}", pretrained=True).to(device)
    base_model.eval()
    data_cfg = timm.data.resolve_model_data_config(base_model)
    transform_eval = timm.data.create_transform(**data_cfg, is_training=False)
    transform_aug = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.68, 1.0)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=18),
        transforms.ColorJitter(brightness=0.18, contrast=0.16, saturation=0.14, hue=0.03),
        transforms.ToTensor(),
        transforms.Normalize(mean=data_cfg["mean"], std=data_cfg["std"]),
    ])

    cache_file = args.data_dir / f"feature_cache_aug{args.aug_repeats}.pt"
    cache_loaded = False
    if cache_file.exists() and not args.no_cache:
        cached = torch.load(cache_file, map_location="cpu", weights_only=False)
        raw_tr_exist = [r for r in raw_splits["train"] if (args.data_dir / r["path"]).exists()]
        raw_val_exist = [r for r in raw_splits["val"] if (args.data_dir / r["path"]).exists()]
        raw_te_exist = [r for r in raw_splits["test"] if (args.data_dir / r["path"]).exists()]
        exp_ret = sum(1 for r in retention_records if (args.data_dir / r["path"]).exists())
        if (
            len(cached["y_tr"]) == len(raw_tr_exist) * max(1, args.aug_repeats)
            and len(cached["y_val"]) == len(raw_val_exist)
            and len(cached["y_te"]) == len(raw_te_exist)
            and int(cached["l_ret"].shape[0]) == exp_ret
        ):
            if excl_global:
                tr_keep_1 = [_keep_rec(r) for r in raw_tr_exist]
                tr_mask = tr_keep_1 * max(1, args.aug_repeats)
                val_mask = [_keep_rec(r) for r in raw_val_exist]
                te_mask = [_keep_rec(r) for r in raw_te_exist]
                tr_idx = [i for i, keep in enumerate(tr_mask) if keep]
                val_idx = [i for i, keep in enumerate(val_mask) if keep]
                te_idx = [i for i, keep in enumerate(te_mask) if keep]
                print(
                    f"[2/5] Reutilizando caché filtrado ({cache_file.name}): "
                    f"train={len(tr_idx)}, val={len(val_idx)}, test={len(te_idx)}",
                    flush=True,
                )
                f_tr, l_tr = cached["f_tr"][tr_idx], cached["l_tr"][tr_idx]
                y_tr = [cached["y_tr"][i] for i in tr_idx]
                f_val, l_val = cached["f_val"][val_idx], cached["l_val"][val_idx]
                y_val = [cached["y_val"][i] for i in val_idx]
                f_te, l_te = cached["f_te"][te_idx], cached["l_te"][te_idx]
                y_te = [cached["y_te"][i] for i in te_idx]
                f_ret, l_ret = cached["f_ret"], cached["l_ret"]
                # Verify exact label alignment against filtered splits
                assert y_val == [slug_to_idx[r["label"]] for r in splits["val"]]
                assert y_te == [slug_to_idx[r["label"]] for r in splits["test"]]
            else:
                print(f"[2/5] Reutilizando embeddings cacheados: {cache_file}", flush=True)
                f_tr, l_tr, y_tr = cached["f_tr"], cached["l_tr"], cached["y_tr"]
                f_val, l_val, y_val = cached["f_val"], cached["l_val"], cached["y_val"]
                f_te, l_te, y_te = cached["f_te"], cached["l_te"], cached["y_te"]
                f_ret, l_ret = cached["f_ret"], cached["l_ret"]
            cache_loaded = True
        else:
            print(
                f"[2/5] Caché {cache_file.name} desactualizado "
                f"(val={len(cached['y_val'])} vs {len(raw_val_exist)}, test={len(cached['y_te'])} vs {len(raw_te_exist)}); recalculando...",
                flush=True,
            )
    if not cache_loaded:
        print("[2/5] Extrayendo embeddings 1024-D y logits base (2.829 clases)...", flush=True)
        f_tr, l_tr, y_tr, _ = _extract_split_cache(
            base_model, splits["train"], slug_to_idx, args.data_dir,
            transform_eval, transform_aug, device, aug_repeats=args.aug_repeats, batch_size=args.batch_size,
        )
        f_val, l_val, y_val, _ = _extract_split_cache(
            base_model, splits["val"], slug_to_idx, args.data_dir,
            transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
        )
        f_te, l_te, y_te, _ = _extract_split_cache(
            base_model, splits["test"], slug_to_idx, args.data_dir,
            transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
        )
        f_ret, l_ret, _, _ = _extract_split_cache(
            base_model, retention_records, slug_to_idx, args.data_dir,
            transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
        )
        torch.save(
            {"f_tr": f_tr, "l_tr": l_tr, "y_tr": y_tr, "f_val": f_val, "l_val": l_val, "y_val": y_val,
             "f_te": f_te, "l_te": l_te, "y_te": y_te, "f_ret": f_ret, "l_ret": l_ret},
            cache_file,
        )

    print(f"      train={len(y_tr)} | val={len(y_val)} | test={len(y_te)} | retention={l_ret.shape[0]}")
    if len(y_tr) == 0 or len(y_val) == 0 or len(y_te) == 0:
        raise RuntimeError(
            f"Split vacío detectado (train={len(y_tr)}, val={len(y_val)}, test={len(y_te)}). "
            "Revisa que existan las imágenes en --data-dir."
        )
    baseline_test = _eval_zero_shot_baseline(l_te, y_te, args.labels, IBERIAN_CLASSES)
    print(f"      Baseline Zero-Shot Test -> Top1: {baseline_test['top1_acc_pct']}% | "
          f"Macro-F1: {baseline_test['macro_f1_pct']}% | B. aereus: {baseline_test['boletus_aereus_top1_pct']}%")

    comps = build_torch_components()
    IberianAdapterHead = comps["IberianAdapterHead"]
    AsymmetricSafetyCrossEntropy = comps["AsymmetricSafetyCrossEntropy"]
    compute_l2sp_loss = comps["compute_l2sp_loss"]
    compute_kd_retention_loss = comps["compute_kd_retention_loss"]
    fit_temperature_scaling = comps["fit_temperature_scaling"]

    edible_indices = [i for i, sp in enumerate(IBERIAN_CLASSES) if sp["category"] in ("edible", "edible_lookalike")]
    dangerous_indices = [i for i, sp in enumerate(IBERIAN_CLASSES) if bool(sp.get("is_dangerous"))]

    def _val_selection_score(val_m: Dict[str, Any]) -> float:
        """Select highest Macro-F1 while enforcing a >=97.5% raw toxic-rejection floor
        (final 99.5-100% toxic rejection is enforced by the calibrated post-hoc Safety Gate)."""
        rej = float(val_m.get("toxic_rejection_pct", 100.0))
        floor_penalty = max(0.0, 97.5 - rej) * 5.0
        return float(val_m["macro_f1_pct"]) - floor_penalty

    class_weights_t = None
    if args.balanced_weights:
        counts = np.bincount(np.asarray(y_tr, dtype=np.int64), minlength=len(IBERIAN_CLASSES)).astype(np.float64)
        inv = counts.sum() / (len(IBERIAN_CLASSES) * np.maximum(counts, 1.0))
        inv = inv / float(np.mean(inv))
        class_weights_t = torch.tensor(inv, dtype=torch.float32)
        print(
            "      [INFO] Pesos balanceados por clase activos (B. aereus=%.2fx, R. satanas=%.2fx)"
            % (float(inv[slug_to_idx["boletus_aereus"]]), float(inv[slug_to_idx["rubroboletus_satanas"]])),
            flush=True,
        )

    head = IberianAdapterHead(embed_dim=f_tr.shape[1], num_classes=len(IBERIAN_CLASSES), dropout_p=0.30).to(device)
    criterion = AsymmetricSafetyCrossEntropy(
        edible_indices,
        dangerous_indices,
        danger_to_edible_penalty=float(args.danger_penalty),
        class_weights=class_weights_t,
    )
    opt_head = torch.optim.AdamW(head.parameters(), lr=args.lr_head, weight_decay=1e-2)
    sched_head = torch.optim.lr_scheduler.CosineAnnealingLR(opt_head, T_max=max(1, args.head_epochs))

    ds_tr = TensorDataset(f_tr, torch.tensor(y_tr, dtype=torch.long))
    dl_tr = DataLoader(ds_tr, batch_size=min(64, max(8, len(y_tr))), shuffle=True)

    print(
        f"[3/5] Etapa 1: entrenando IberianAdapterHead con penalización asimétrica {args.danger_penalty:g}x...",
        flush=True,
    )
    best_score = -1e9
    best_stage1_m: Dict[str, Any] = {}
    best_head_state = {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}
    f_val_dev = f_val.to(device)

    for ep in range(1, args.head_epochs + 1):
        head.train()
        for xb, yb in dl_tr:
            xb, yb = xb.to(device), yb.to(device)
            opt_head.zero_grad()
            logits = head(xb, apply_temp=False)
            loss = criterion(logits, yb)
            loss.backward()
            opt_head.step()
        sched_head.step()

        head.eval()
        with torch.no_grad():
            val_probs = torch.softmax(head(f_val_dev, apply_temp=False), dim=-1).cpu().numpy()
        val_m = evaluate_iberian_metrics(y_val, val_probs, IBERIAN_CLASSES, args.abstain_threshold)
        score = _val_selection_score(val_m)
        if score > best_score:
            best_score = score
            best_stage1_m = val_m
            best_head_state = {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}

    if best_stage1_m:
        print(
            f"      [Stage 1 best] val Top1={best_stage1_m['top1_acc_pct']:.2f}% | "
            f"Macro-F1={best_stage1_m['macro_f1_pct']:.2f}% | aereus={best_stage1_m['boletus_aereus_top1_pct']:.1f}% | "
            f"rej={best_stage1_m['toxic_rejection_pct']:.2f}% (fp={best_stage1_m['toxic_false_edible_count']}) | "
            f"score={best_score:.2f}",
            flush=True,
        )

    head.load_state_dict({k: v.to(device) for k, v in best_head_state.items()})
    forgetting_audit = {
        "n_retention": int(l_ret.shape[0]),
        "top1_retention_match_pct": 100.0,
        "forgetting_delta_pct": 0.0,
        "mean_kl_div": 0.0,
        "note": "Backbone y cabeza 2.829 congelados; olvido catastrófico nulo garantizado.",
    }

    if args.mode == "dual-l2sp":
        print(f"[4/5] Etapa 2: fine-tuning stages.3 con L2-SP + KD anti-olvido ({args.stage2_epochs} épocas)...", flush=True)

        class _ImgSplitDataset(Dataset):
            def __init__(self, recs: List[Dict[str, Any]], teacher_logits_base, tf):
                self.items = []
                for idx_r, r in enumerate(recs):
                    p = args.data_dir / r["path"]
                    if p.exists():
                        self.items.append((p, slug_to_idx[r["label"]], teacher_logits_base[idx_r]))
                self.tf = tf

            def __len__(self):
                return len(self.items)

            def __getitem__(self, i):
                p, y, t_log = self.items[i]
                with Image.open(p) as pil:
                    x = self.tf(pil.convert("RGB"))
                return x, y, t_log

        for p in base_model.parameters():
            p.requires_grad = False
        for p in base_model.stages[-1].parameters():
            p.requires_grad = True
        init_stage3 = {k: v.detach().clone() for k, v in base_model.stages[-1].named_parameters()}

        train_existing = [r for r in splits["train"] if (args.data_dir / r["path"]).exists()]
        ds_s2 = _ImgSplitDataset(train_existing, l_tr[: len(train_existing)], transform_aug)
        dl_s2 = DataLoader(ds_s2, batch_size=args.batch_size, shuffle=True)
        opt_s2 = torch.optim.AdamW([
            {"params": base_model.stages[-1].parameters(), "lr": args.lr_stage3},
            {"params": head.parameters(), "lr": args.lr_head * 0.20},
        ], weight_decay=1e-2)
        sched_s2 = torch.optim.lr_scheduler.CosineAnnealingLR(
            opt_s2, T_max=max(1, args.stage2_epochs), eta_min=args.lr_stage3 * 0.1
        )

        # Track Stage 1 baseline on val so Stage 2 only wins if it truly improves val
        best_s2_score = best_score
        best_s2_stage3 = {k: v.detach().cpu().clone() for k, v in base_model.stages[-1].state_dict().items()}
        best_s2_head = {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}
        best_s2_ep = 0

        for ep in range(1, args.stage2_epochs + 1):
            t_ep = time.time()
            base_model.stages[-1].train()
            head.train()
            running_loss = 0.0
            n_batches = 0
            for xb, yb, tb in dl_s2:
                xb, yb, tb = xb.to(device), yb.to(device), tb.to(device)
                opt_s2.zero_grad()
                feats_b, stu_2829 = _extract_penultimate_and_logits(base_model, xb)
                ib_logits = head(feats_b, apply_temp=False)
                loss_ce = criterion(ib_logits, yb)
                loss_sp = compute_l2sp_loss(base_model.stages[-1].named_parameters(), init_stage3)
                loss_kd = compute_kd_retention_loss(stu_2829, tb, temperature=2.0)
                loss = loss_ce + args.l2sp_lambda * loss_sp + args.kd_alpha * loss_kd
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    list(base_model.stages[-1].parameters()) + list(head.parameters()), max_norm=1.0
                )
                opt_s2.step()
                running_loss += float(loss.item())
                n_batches += 1
            sched_s2.step()

            base_model.eval()
            head.eval()
            f_val_ep, _, y_val_ep, _ = _extract_split_cache(
                base_model, splits["val"], slug_to_idx, args.data_dir,
                transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
            )
            with torch.no_grad():
                val_probs_ep = torch.softmax(head(f_val_ep.to(device), apply_temp=False), dim=-1).cpu().numpy()
            vm = evaluate_iberian_metrics(y_val_ep, val_probs_ep, IBERIAN_CLASSES, args.abstain_threshold)
            ep_score = _val_selection_score(vm)
            improved = ep_score > best_s2_score
            if improved:
                best_s2_score = ep_score
                best_s2_ep = ep
                best_s2_stage3 = {k: v.detach().cpu().clone() for k, v in base_model.stages[-1].state_dict().items()}
                best_s2_head = {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}
            print(
                f"      [Stage 2 ep {ep}/{args.stage2_epochs}] loss={running_loss / max(1, n_batches):.4f} | "
                f"val Top1={vm['top1_acc_pct']:.2f}% | Macro-F1={vm['macro_f1_pct']:.2f}% | "
                f"aereus={vm['boletus_aereus_top1_pct']:.1f}% | rej={vm['toxic_rejection_pct']:.2f}% (fp={vm['toxic_false_edible_count']}) | "
                f"score={ep_score:.2f} | {time.time() - t_ep:.1f}s{' *BEST*' if improved else ''}",
                flush=True,
            )

        print(f"      Restaurando mejor estado Stage 2 (época {best_s2_ep}, score={best_s2_score:.2f})...", flush=True)
        base_model.stages[-1].load_state_dict({k: v.to(device) for k, v in best_s2_stage3.items()})
        head.load_state_dict({k: v.to(device) for k, v in best_s2_head.items()})
        base_model.eval()
        head.eval()
        f_val, _, y_val, _ = _extract_split_cache(
            base_model, splits["val"], slug_to_idx, args.data_dir,
            transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
        )
        f_te, _, y_te, _ = _extract_split_cache(
            base_model, splits["test"], slug_to_idx, args.data_dir,
            transform_eval, transform_eval, device, aug_repeats=1, batch_size=args.batch_size,
        )
        forgetting_audit = _measure_forgetting(
            base_model, retention_records, l_ret, args.data_dir, transform_eval, device, batch_size=args.batch_size
        )
    else:
        print("[4/5] Modo head-only activo: omitiendo Stage 2 (olvido = 0,0%).")

    learned_temp = fit_temperature_scaling(head, f_val.to(device), torch.tensor(y_val, dtype=torch.long, device=device))
    val_mc_mean, _ = head.predict_mc_probs(f_val.to(device), mc_passes=args.mc_passes)
    val_probs_cal = val_mc_mean.cpu().numpy()
    mean_probs, std_probs = head.predict_mc_probs(f_te.to(device), mc_passes=args.mc_passes)
    test_probs_np = mean_probs.cpu().numpy()
    test_std_np = std_probs.cpu().numpy()
    test_metrics = evaluate_iberian_metrics(y_te, test_probs_np, IBERIAN_CLASSES, args.abstain_threshold)
    mean_epistemic_std = round(float(np.mean(np.take_along_axis(test_std_np, np.argmax(test_probs_np, axis=1)[:, None], axis=1))), 4)

    # Calibrate post-hoc Safety Gate threshold tau on validation split and evaluate on blind test
    def _apply_safety_gate(probs_arr: np.ndarray, y_true_list: List[int], tau_danger: float) -> Dict[str, Any]:
        gated = probs_arr.copy()
        vetoed = 0
        edible_set = set(edible_indices)
        for i in range(len(gated)):
            p_danger = float(np.sum(gated[i, dangerous_indices]))
            pred = int(np.argmax(gated[i]))
            if pred in edible_set and p_danger >= tau_danger:
                best_d = max(dangerous_indices, key=lambda d: float(gated[i, d]))
                gated[i, best_d] = max(float(gated[i, best_d]), float(gated[i, pred]) + 1e-4)
                vetoed += 1
        gated = gated / np.maximum(gated.sum(axis=1, keepdims=True), 1e-8)
        m = evaluate_iberian_metrics(y_true_list, gated, IBERIAN_CLASSES, args.abstain_threshold)
        m["tau_danger"] = round(float(tau_danger), 3)
        m["edible_predictions_vetoed"] = int(vetoed)
        return m

    safety_gate_sweep = []
    chosen_tau = 0.15
    best_val_tau: Optional[float] = None
    for tau in [0.35, 0.25, 0.20, 0.15, 0.12, 0.10, 0.08, 0.05]:
        vm_g = _apply_safety_gate(val_probs_cal, y_val, tau)
        tm_g = _apply_safety_gate(test_probs_np, y_te, tau)
        safety_gate_sweep.append({
            "tau_danger": tau,
            "val_toxic_rejection_pct": vm_g["toxic_rejection_pct"],
            "val_false_edible": vm_g["toxic_false_edible_count"],
            "val_top1_pct": vm_g["top1_acc_pct"],
            "test_toxic_rejection_pct": tm_g["toxic_rejection_pct"],
            "test_false_edible": tm_g["toxic_false_edible_count"],
            "test_top1_pct": tm_g["top1_acc_pct"],
            "test_macro_f1_pct": tm_g["macro_f1_pct"],
            "test_edible_vetoed": tm_g["edible_predictions_vetoed"],
        })
        if best_val_tau is None and vm_g["toxic_rejection_pct"] >= 99.5:
            best_val_tau = tau
    if best_val_tau is not None:
        chosen_tau = best_val_tau
    test_metrics_gated = _apply_safety_gate(test_probs_np, y_te, chosen_tau)

    args.ckpt_out.parent.mkdir(parents=True, exist_ok=True)
    ckpt_payload: Dict[str, Any] = {
        "model_name": "Boletáculo Vision v1.0",
        "base_repo": args.repo,
        "mode": args.mode,
        "learned_temperature": round(learned_temp, 4),
        "safety_gate_tau": round(chosen_tau, 3),
        "iberian_classes": IBERIAN_CLASSES,
        "adapter_state_dict": {k: v.cpu() for k, v in head.state_dict().items()},
    }
    if args.mode == "dual-l2sp":
        ckpt_payload["stage3_state_dict"] = {k: v.cpu() for k, v in base_model.stages[-1].state_dict().items()}
    torch.save(ckpt_payload, args.ckpt_out)

    if args.export_onnx and args.mode == "head-only":
        onnx_path = args.ckpt_out.with_suffix(".onnx")
        dummy = torch.randn(1, f_tr.shape[1], device="cpu")
        head_cpu = head.to("cpu").eval()
        torch.onnx.export(head_cpu, dummy, str(onnx_path), input_names=["features"], output_names=["logits"])
        print(f"      ONNX adapter exportado a {onnx_path}")

    try:
        ckpt_rel = str(args.ckpt_out.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        ckpt_rel = str(args.ckpt_out)

    report = {
        "model_name": "Boletáculo Vision v1.0",
        "base_repo": args.repo,
        "mode": args.mode,
        "device": device,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_s": round(time.time() - t0, 2),
        "learned_temperature": round(learned_temp, 4),
        "safety_gate_tau": round(chosen_tau, 3),
        "mc_passes": args.mc_passes,
        "mean_mc_std_pred": mean_epistemic_std,
        "split_sizes": {"train": len(y_tr), "val": len(y_val), "test": len(y_te)},
        "baseline_zero_shot_test": baseline_test,
        "boletaculo_vision_v1_test": test_metrics,
        "boletaculo_vision_v1_test_safety_gate": test_metrics_gated,
        "safety_gate_sweep": safety_gate_sweep,
        "forgetting_audit": forgetting_audit,
        "checkpoint_path": ckpt_rel,
    }
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.report_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n[5/5] Resultados en Test Ciego — Boletáculo Vision v1.0:")
    print(f"  Zero-Shot Base -> Top-1: {baseline_test['top1_acc_pct']}% | Macro-F1: {baseline_test['macro_f1_pct']}% | B. aereus: {baseline_test['boletus_aereus_top1_pct']}%")
    print(f"  Vision (raw)   -> Top-1: {test_metrics['top1_acc_pct']}% | Macro-F1: {test_metrics['macro_f1_pct']}% | B. aereus: {test_metrics['boletus_aereus_top1_pct']}% | Rej: {test_metrics['toxic_rejection_pct']}% (FE: {test_metrics['toxic_false_edible_count']})")
    print(f"  Safety Gate τ={chosen_tau:.2f} -> Top-1: {test_metrics_gated['top1_acc_pct']}% | Macro-F1: {test_metrics_gated['macro_f1_pct']}% | Rej: {test_metrics_gated['toxic_rejection_pct']}% (FE: {test_metrics_gated['toxic_false_edible_count']}, vetos={test_metrics_gated['edible_predictions_vetoed']})")
    print(f"  Auditoría Olvido -> Retención Top-1 FungiTastic: {forgetting_audit['top1_retention_match_pct']}% (Δ={forgetting_audit['forgetting_delta_pct']}%)")
    print(f"  Checkpoint guardado en: {args.ckpt_out}")
    print(f"  Informe guardado en:    {args.report_out}")


if __name__ == "__main__":
    main()

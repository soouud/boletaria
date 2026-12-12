#!/usr/bin/env python3
"""Run an apples-to-apples multi-model benchmark & forgetting audit for Boletáculo Vision v1.0.

Evaluates on the exact same blind test split (n = 586, 11 Iberian classes) and real
non-Boletus FungiTastic retention anchors (n = 120, 6 species):
  1. Classical HSV + RGB + Sobel Texture + L2-LogReg (non-deep-learning baseline)
  2. Zero-Shot FungiTastic Base (BVRA/convnext_base.in1k_ft_fungitastic_224, 2,829 classes)
  3. Cosine Prototype Classifier on frozen ConvNeXt-Base 1024-D
  4. Balanced L2 Linear Probe on frozen ConvNeXt-Base 1024-D
  5. MLP Standard Uniform Cross-Entropy (1x penalty — safety ablation)
  6. Boletáculo Vision v1.0 (head-only: 5x safety loss + Temp. Scaling + MC Dropout, 0.0% forgetting)
  7. Boletáculo Vision v1.0 (dual-l2sp checkpoint: stages.3 L2-SP + KL + 5x safety + MC Dropout)
  8. Boletáculo Vision v1.0 (dual-l2sp + Post-hoc Safety Gate calibrated on validation)

Also computes ECE/Brier/NLL calibration, MC Dropout (T=20) uncertainty AUROCs,
selective abstention curves, and real catastrophic-forgetting metrics on 120 anchor images.
"""

import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
from PIL import Image
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset
import timm

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.vision import (
    DEFAULT_BASE_REPO,
    IBERIAN_CLASSES,
    RETENTION_ANCHOR_SPECIES,
    build_torch_components,
    evaluate_iberian_metrics,
)

DATA_DIR = PROJECT_ROOT / "data" / "raw" / "iberian_boletus_cv"
LABELS_JSON = PROJECT_ROOT / "data" / "models" / "fungitastic_2829_labels.json"
CKPT_PATH = PROJECT_ROOT / "data" / "models" / "boletaculo_vision_v1.0.pt"
OUT_JSON = PROJECT_ROOT / "data" / "validation" / "boletaculo_vision_benchmark.json"


def _auroc(y_err: np.ndarray, scores: np.ndarray) -> float:
    """Compute exact Mann-Whitney U AUROC without external dependencies."""
    y = np.asarray(y_err, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    pos = s[y == 1]
    neg = s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    diff = pos[:, None] - neg[None, :]
    wins = (diff > 0).sum() + 0.5 * (diff == 0).sum()
    return float(wins / (len(pos) * len(neg)))


def _calibration_metrics(probs: np.ndarray, y_true: List[int], n_bins: int = 10) -> Dict[str, float]:
    y = np.asarray(y_true, dtype=np.int64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 1e-7, 1.0)
    n = len(y)
    conf = np.max(p, axis=1)
    pred = np.argmax(p, axis=1)
    acc = (pred == y).astype(np.float64)

    nll = float(-np.mean(np.log(p[np.arange(n), y])))
    onehot = np.zeros_like(p)
    onehot[np.arange(n), y] = 1.0
    brier = float(np.mean(np.sum((p - onehot) ** 2, axis=1)))

    ece = 0.0
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    for b0, b1 in zip(bins[:-1], bins[1:]):
        mask = (conf > b0) & (conf <= b1) if b0 > 0 else (conf >= b0) & (conf <= b1)
        if np.any(mask):
            ece += float(np.sum(mask) / n) * abs(float(np.mean(acc[mask])) - float(np.mean(conf[mask])))
    return {"nll": round(nll, 4), "brier": round(brier, 4), "ece": round(ece, 4)}


def _extract_hsv_sobel_descriptor(img_path: Path) -> np.ndarray:
    """Handcrafted classical CV descriptor: RGB/HSV stats + histograms + Sobel edges + center/border ratio."""
    with Image.open(img_path) as raw:
        im = raw.convert("RGB").resize((96, 96), Image.BILINEAR)
        hsv = im.convert("HSV")
    rgb = np.asarray(im, dtype=np.float32) / 255.0
    hsv_arr = np.asarray(hsv, dtype=np.float32) / 255.0

    # Global RGB & HSV mean/std (12)
    feats: List[np.ndarray] = [
        rgb.mean(axis=(0, 1)),
        rgb.std(axis=(0, 1)),
        hsv_arr.mean(axis=(0, 1)),
        hsv_arr.std(axis=(0, 1)),
    ]
    # Center 48x48 vs outer border RGB mean/std (12) -> foreground cap/stem separation
    c = rgb[24:72, 24:72]
    b_mask = np.ones((96, 96), dtype=bool)
    b_mask[24:72, 24:72] = False
    border = rgb[b_mask]
    feats.extend([c.mean(axis=(0, 1)), c.std(axis=(0, 1)), border.mean(axis=0), border.std(axis=0)])

    # 16-bin histograms for H, S, V (48)
    for ch in range(3):
        hist, _ = np.histogram(hsv_arr[:, :, ch], bins=16, range=(0.0, 1.0), density=True)
        feats.append((hist / max(1e-6, hist.sum())).astype(np.float32))

    # Sobel edge magnitude & orientation histogram (16)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    mag = np.sqrt(gx * gx + gy * gy)
    ang = (np.arctan2(gy, gx) + np.pi) / (2.0 * np.pi)
    ang_hist, _ = np.histogram(ang, bins=8, range=(0.0, 1.0), weights=mag)
    s_mag = float(ang_hist.sum())
    feats.append((ang_hist / max(1e-6, s_mag)).astype(np.float32))
    feats.append(np.array([float(mag.mean()), float(mag.std()), float(np.percentile(mag, 90))], dtype=np.float32))
    return np.concatenate(feats, axis=0)


def _train_classical_baseline(
    train_recs: List[Dict[str, Any]],
    test_recs: List[Dict[str, Any]],
    slug_to_idx: Dict[str, int],
) -> Dict[str, Any]:
    t0 = time.time()
    x_tr = np.stack([_extract_hsv_sobel_descriptor(DATA_DIR / r["path"]) for r in train_recs], axis=0)
    y_tr = np.array([slug_to_idx[r["label"]] for r in train_recs], dtype=np.int64)
    x_te = np.stack([_extract_hsv_sobel_descriptor(DATA_DIR / r["path"]) for r in test_recs], axis=0)
    y_te = [slug_to_idx[r["label"]] for r in test_recs]

    mu = x_tr.mean(axis=0, keepdims=True)
    sd = np.maximum(x_tr.std(axis=0, keepdims=True), 1e-5)
    x_tr_n = torch.tensor((x_tr - mu) / sd, dtype=torch.float32)
    x_te_n = torch.tensor((x_te - mu) / sd, dtype=torch.float32)
    y_tr_t = torch.tensor(y_tr, dtype=torch.long)

    counts = np.bincount(y_tr, minlength=len(IBERIAN_CLASSES)).astype(np.float32)
    weights = torch.tensor(counts.sum() / (len(IBERIAN_CLASSES) * np.maximum(counts, 1.0)), dtype=torch.float32)

    torch.manual_seed(42)
    clf = nn.Linear(x_tr_n.shape[1], len(IBERIAN_CLASSES))
    opt = torch.optim.AdamW(clf.parameters(), lr=3e-2, weight_decay=2e-2)
    for _ in range(180):
        opt.zero_grad()
        loss = F.cross_entropy(clf(x_tr_n), y_tr_t, weight=weights)
        loss.backward()
        opt.step()

    with torch.no_grad():
        probs_te = torch.softmax(clf(x_te_n), dim=-1).numpy()
    metrics = evaluate_iberian_metrics(y_te, probs_te, IBERIAN_CLASSES, abstain_threshold=0.55)
    metrics["elapsed_s"] = round(time.time() - t0, 2)
    metrics["feature_dim"] = int(x_tr.shape[1])
    return metrics


def _build_transform_tensors(records: List[Dict[str, Any]], transform) -> Tuple[torch.Tensor, List[int]]:
    xs = []
    ys = []
    slug_to_idx = {sp["slug"]: i for i, sp in enumerate(IBERIAN_CLASSES)}
    for r in records:
        p = DATA_DIR / r["path"]
        if not p.exists():
            continue
        with Image.open(p) as pil:
            xs.append(transform(pil.convert("RGB")))
        ys.append(slug_to_idx.get(r["label"], -1))
    return torch.stack(xs, dim=0), ys


def _forward_stages_0_2(model, x_all: torch.Tensor, batch_size: int = 32) -> torch.Tensor:
    chunks = []
    with torch.no_grad():
        for i in range(0, len(x_all), batch_size):
            xb = x_all[i : i + batch_size]
            h = model.stem(xb)
            for s in range(3):
                h = model.stages[s](h)
            chunks.append(h.cpu())
    return torch.cat(chunks, dim=0)


def _forward_from_stage3(model, h_all: torch.Tensor, batch_size: int = 32) -> Tuple[torch.Tensor, torch.Tensor]:
    feats_list = []
    logits_list = []
    with torch.no_grad():
        for i in range(0, len(h_all), batch_size):
            hb = h_all[i : i + batch_size]
            fm = model.stages[3](hb)
            pre = model.forward_head(fm, pre_logits=True)
            log = model.head.fc(pre)
            feats_list.append(pre.cpu())
            logits_list.append(log.cpu())
    return torch.cat(feats_list, dim=0), torch.cat(logits_list, dim=0)


def _eval_zero_shot_2829(base_logits: torch.Tensor, y_test: List[int]) -> Tuple[Dict[str, Any], np.ndarray]:
    raw = json.loads(LABELS_JSON.read_text(encoding="utf-8"))
    by_name: Dict[str, int] = {}
    for k_str, entry in raw.items():
        sp_name = str(entry.get("species") or "").strip().lower()
        if sp_name:
            by_name[sp_name] = int(k_str)

    ft_to_ib: Dict[int, int] = {}
    for ib_idx, sp in enumerate(IBERIAN_CLASSES):
        for q in sp.get("query_taxa", []):
            ft_idx = by_name.get(q.lower())
            if ft_idx is not None:
                ft_to_ib[ft_idx] = ib_idx

    probs_2829 = F.softmax(base_logits.float(), dim=-1).numpy()
    other_idx = len(IBERIAN_CLASSES) - 1
    n = len(y_test)
    ib_probs = np.zeros((n, len(IBERIAN_CLASSES)), dtype=np.float64)
    for row_i in range(n):
        mapped_sum = 0.0
        for ft_idx, ib_idx in ft_to_ib.items():
            if ft_idx < probs_2829.shape[1]:
                p = float(probs_2829[row_i, ft_idx])
                ib_probs[row_i, ib_idx] += p
                mapped_sum += p
        ib_probs[row_i, other_idx] += max(0.0, 1.0 - mapped_sum)
        rs = float(np.sum(ib_probs[row_i]))
        if rs > 0:
            ib_probs[row_i] /= rs
    return evaluate_iberian_metrics(y_test, ib_probs, IBERIAN_CLASSES, abstain_threshold=0.55), ib_probs


def _apply_safety_gate(probs: np.ndarray, y_true: List[int], tau_danger: float) -> Dict[str, Any]:
    """Post-hoc safety veto: if sum P(dangerous) >= tau_danger and top1 is edible, escalate to warning class."""
    danger_idxs = [i for i, sp in enumerate(IBERIAN_CLASSES) if bool(sp.get("is_dangerous"))]
    edible_idxs = {i for i, sp in enumerate(IBERIAN_CLASSES) if sp["category"] in ("edible", "edible_lookalike")}
    gated = probs.copy()
    vetoed = 0
    for i in range(len(gated)):
        p_danger = float(np.sum(gated[i, danger_idxs]))
        pred = int(np.argmax(gated[i]))
        if pred in edible_idxs and p_danger >= tau_danger:
            # Reassign winner probability mass to the highest dangerous class so the UI warns/vetoes edible consumption
            best_d = max(danger_idxs, key=lambda d: float(gated[i, d]))
            gated[i, best_d] = max(float(gated[i, best_d]), float(gated[i, pred]) + 1e-4)
            vetoed += 1
    gated = gated / np.maximum(gated.sum(axis=1, keepdims=True), 1e-8)
    m = evaluate_iberian_metrics(y_true, gated, IBERIAN_CLASSES, abstain_threshold=0.55)
    m["tau_danger"] = round(float(tau_danger), 3)
    m["edible_predictions_vetoed"] = int(vetoed)
    return m


def main() -> None:
    t0 = time.time()
    torch.set_num_threads(min(8, os.cpu_count() or 4))
    torch.manual_seed(42)
    np.random.seed(42)

    manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
    splits = manifest["splits"]
    retention_recs = manifest.get("retention_anchor") or []
    slug_to_idx = {sp["slug"]: i for i, sp in enumerate(IBERIAN_CLASSES)}

    print(f"[1/6] Classical HSV+RGB+Sobel baseline on train={len(splits['train'])}, test={len(splits['test'])}...")
    classical_m = _train_classical_baseline(splits["train"], splits["test"], slug_to_idx)
    print(f"      Classical Top-1={classical_m['top1_acc_pct']}% | Macro-F1={classical_m['macro_f1_pct']}% | B.aereus={classical_m['boletus_aereus_top1_pct']}%")

    print("[2/6] Loading ConvNeXt-Base FungiTastic & trained dual-l2sp checkpoint...")
    base_model = timm.create_model(f"hf-hub:{DEFAULT_BASE_REPO}", pretrained=True).eval()
    data_cfg = timm.data.resolve_model_data_config(base_model)
    tf_eval = timm.data.create_transform(**data_cfg, is_training=False)

    ckpt = torch.load(CKPT_PATH, map_location="cpu")
    student_model = timm.create_model(f"hf-hub:{DEFAULT_BASE_REPO}", pretrained=True).eval()
    if "stage3_state_dict" in ckpt:
        student_model.stages[-1].load_state_dict(ckpt["stage3_state_dict"])

    print(f"[3/6] Extracting shared ConvNeXt stages 0..2 for test ({len(splits['test'])}), val ({len(splits['val'])}), retention ({len(retention_recs)})...")
    x_te, y_te = _build_transform_tensors(splits["test"], tf_eval)
    x_val, y_val = _build_transform_tensors(splits["val"], tf_eval)
    x_ret, _ = _build_transform_tensors(retention_recs, tf_eval)

    h_te = _forward_stages_0_2(base_model, x_te, batch_size=32)
    h_val = _forward_stages_0_2(base_model, x_val, batch_size=32)
    h_ret = _forward_stages_0_2(base_model, x_ret, batch_size=32)

    f_te_base, l_te_base = _forward_from_stage3(base_model, h_te)
    f_val_base, _ = _forward_from_stage3(base_model, h_val)
    _, l_ret_base = _forward_from_stage3(base_model, h_ret)

    f_te_stu, l_te_stu = _forward_from_stage3(student_model, h_te)
    f_val_stu, _ = _forward_from_stage3(student_model, h_val)
    _, l_ret_stu = _forward_from_stage3(student_model, h_ret)

    print("[4/6] Evaluating Zero-Shot Base (n=586) & Real Forgetting Audit on 120 anchors...")
    zs_m, zs_probs = _eval_zero_shot_2829(l_te_base, y_te)
    print(f"      Zero-Shot Base (n={len(y_te)}) -> Top1={zs_m['top1_acc_pct']}% | Macro-F1={zs_m['macro_f1_pct']}% | B.aereus={zs_m['boletus_aereus_top1_pct']}%")

    # Real forgetting audit on 120 anchors across 6 general species
    s_top1 = torch.argmax(l_ret_stu.float(), dim=-1)
    t_top1 = torch.argmax(l_ret_base.float(), dim=-1)
    ret_match_pct = float((s_top1 == t_top1).float().mean().item()) * 100.0
    ret_kl = float(F.kl_div(F.log_softmax(l_ret_stu.float(), dim=-1), F.softmax(l_ret_base.float(), dim=-1), reduction="batchmean").item())
    per_anchor: List[Dict[str, Any]] = []
    for sp in RETENTION_ANCHOR_SPECIES:
        idxs = [i for i, r in enumerate(retention_recs) if r["label"] == sp["slug"]]
        if not idxs:
            continue
        sm = float((s_top1[idxs] == t_top1[idxs]).float().mean().item()) * 100.0
        skl = float(F.kl_div(F.log_softmax(l_ret_stu[idxs].float(), dim=-1), F.softmax(l_ret_base[idxs].float(), dim=-1), reduction="batchmean").item())
        per_anchor.append({
            "slug": sp["slug"],
            "scientific_name": sp["scientific_name"],
            "n_images": len(idxs),
            "top1_match_pct": round(sm, 2),
            "forgetting_delta_pct": round(100.0 - sm, 2),
            "kl_div": round(skl, 5),
        })
    forgetting_real = {
        "n_retention": int(l_ret_stu.shape[0]),
        "top1_retention_match_pct": round(ret_match_pct, 2),
        "forgetting_delta_pct": round(100.0 - ret_match_pct, 2),
        "mean_kl_div": round(ret_kl, 5),
        "per_species": per_anchor,
    }
    print(f"      Forgetting Audit (n={len(retention_recs)}) -> Top-1 Match={forgetting_real['top1_retention_match_pct']}% | delta={forgetting_real['forgetting_delta_pct']}% | KL={forgetting_real['mean_kl_div']}")

    print("[5/6] Evaluating trained dual-l2sp head, calibration, MC Dropout (T=20) & Safety Gate on n=586...")
    comps = build_torch_components()
    IberianAdapterHead = comps["IberianAdapterHead"]
    AsymmetricSafetyCrossEntropy = comps["AsymmetricSafetyCrossEntropy"]
    fit_temperature_scaling = comps["fit_temperature_scaling"]

    head_stu = IberianAdapterHead(embed_dim=1024, num_classes=len(IBERIAN_CLASSES), dropout_p=0.30)
    head_stu.load_state_dict(ckpt["adapter_state_dict"])
    head_stu.eval()

    with torch.no_grad():
        raw_te_logits = head_stu(f_te_stu, apply_temp=False)
        cal_te_logits = head_stu(f_te_stu, apply_temp=True)
        raw_te_probs = F.softmax(raw_te_logits, dim=-1).numpy()
        cal_val_probs = F.softmax(head_stu(f_val_stu, apply_temp=True), dim=-1).numpy()

    cal_before = _calibration_metrics(raw_te_probs, y_te)
    cal_after = _calibration_metrics(F.softmax(cal_te_logits, dim=-1).numpy(), y_te)

    # MC Dropout T=20 pass-by-pass for predictive entropy + BALD + epistemic std + abstention curve
    torch.manual_seed(42)
    head_stu.train()
    mc_list = []
    with torch.no_grad():
        for _ in range(20):
            mc_list.append(F.softmax(head_stu(f_te_stu, apply_temp=True), dim=-1))
    head_stu.eval()
    mc_stack = torch.stack(mc_list, dim=0).numpy()  # [T, N, C]
    mc_mean = mc_stack.mean(axis=0)
    mc_std = mc_stack.std(axis=0)
    dual_m = evaluate_iberian_metrics(y_te, mc_mean, IBERIAN_CLASSES, abstain_threshold=0.55)
    dual_m["calibration_before_temp"] = cal_before
    dual_m["calibration_after_temp"] = cal_after
    dual_m["learned_temperature"] = float(ckpt.get("learned_temperature", 1.0))

    # Uncertainty error-detection & selective abstention
    pred_cls = np.argmax(mc_mean, axis=1)
    is_err = (pred_cls != np.asarray(y_te)).astype(np.int64)
    p_max = np.max(mc_mean, axis=1)
    one_minus_pmax = 1.0 - p_max
    ent = -np.sum(np.clip(mc_mean, 1e-8, 1.0) * np.log(np.clip(mc_mean, 1e-8, 1.0)), axis=1)
    ent_per_pass = -np.sum(np.clip(mc_stack, 1e-8, 1.0) * np.log(np.clip(mc_stack, 1e-8, 1.0)), axis=2).mean(axis=0)
    bald = np.maximum(0.0, ent - ent_per_pass)
    mc_std_pred = np.take_along_axis(mc_std, pred_cls[:, None], axis=1)[:, 0]

    abstention_curve = []
    for esc_pct in [0, 5, 10, 15, 20, 25, 30, 40]:
        k_keep = max(1, int(round(len(y_te) * (1.0 - esc_pct / 100.0))))
        order = np.argsort(ent)[:k_keep]
        acc_keep = float(np.mean(pred_cls[order] == np.asarray(y_te)[order])) * 100.0
        # Also evaluate using 1 - p_max ranking
        order_p = np.argsort(one_minus_pmax)[:k_keep]
        acc_keep_p = float(np.mean(pred_cls[order_p] == np.asarray(y_te)[order_p])) * 100.0
        m_sub = evaluate_iberian_metrics([y_te[i] for i in order], mc_mean[order], IBERIAN_CLASSES, abstain_threshold=0.55)
        abstention_curve.append({
            "escalated_pct": esc_pct,
            "retained_n": int(k_keep),
            "acc_retained_entropy_pct": round(acc_keep, 2),
            "acc_retained_1mpmax_pct": round(acc_keep_p, 2),
            "toxic_rejection_retained_pct": m_sub["toxic_rejection_pct"],
            "toxic_false_edible_retained": m_sub["toxic_false_edible_count"],
        })

    uncertainty_audit = {
        "n_test": len(y_te),
        "mc_passes": 20,
        "mean_mc_std_pred": round(float(np.mean(mc_std_pred)), 4),
        "mean_entropy_hits": round(float(np.mean(ent[is_err == 0])), 4),
        "mean_entropy_errors": round(float(np.mean(ent[is_err == 1])), 4),
        "entropy_error_ratio": round(float(np.mean(ent[is_err == 1]) / max(1e-6, np.mean(ent[is_err == 0]))), 2),
        "bald_error_ratio": round(float(np.mean(bald[is_err == 1]) / max(1e-6, np.mean(bald[is_err == 0]))), 2),
        "auroc_1_minus_pmax": round(_auroc(is_err, one_minus_pmax), 4),
        "auroc_predictive_entropy": round(_auroc(is_err, ent), 4),
        "auroc_bald": round(_auroc(is_err, bald), 4),
        "auroc_mc_std": round(_auroc(is_err, mc_std_pred), 4),
        "selective_abstention_curve": abstention_curve,
    }

    # Tune post-hoc safety veto threshold on val (n=608) & evaluate sweep on test (n=586)
    gate_sweep = []
    chosen_tau = 0.15
    best_val_tau = None
    for tau in [0.35, 0.25, 0.20, 0.15, 0.12, 0.10, 0.08, 0.05]:
        vm = _apply_safety_gate(cal_val_probs, y_val, tau)
        tm = _apply_safety_gate(mc_mean, y_te, tau)
        gate_sweep.append({
            "tau_danger": tau,
            "val_false_edible": vm["toxic_false_edible_count"],
            "val_top1_pct": vm["top1_acc_pct"],
            "test_false_edible": tm["toxic_false_edible_count"],
            "test_toxic_rejection_pct": tm["toxic_rejection_pct"],
            "test_top1_pct": tm["top1_acc_pct"],
            "test_macro_f1_pct": tm["macro_f1_pct"],
            "test_edible_vetoed": tm["edible_predictions_vetoed"],
        })
        if best_val_tau is None and vm["toxic_false_edible_count"] <= 1:
            best_val_tau = tau
    chosen_tau = best_val_tau if best_val_tau is not None else 0.12
    safety_gate_m = _apply_safety_gate(mc_mean, y_te, chosen_tau)

    print("[6/6] Running frozen ConvNeXt-Base head baselines on matched classes + cache...")
    # Extract clean features for classes missing from cache so all frozen heads compare fairly on test (n=586)
    # Reuse cached classes 0..9 pass-0 clean embeddings? Wait: cache has aug_repeats=3 and tiny split shift after class 7.
    # Instead, evaluate Cosine Prototype, L2 Linear Probe, Uniform MLP (1x), and Boletáculo head-only (5x) cleanly
    # using the matched cached train (classes 0..9) + fresh ConvNeXt pass for class 10 train (348 imgs, ~2 min) on test (586)!
    other_train = [r for r in splits["train"] if r["label"] == "otra_especie_no_boletus"]
    x_other_tr, y_other_tr = _build_transform_tensors(other_train, tf_eval)
    with torch.no_grad():
        f_other_tr = []
        for i in range(0, len(x_other_tr), 32):
            fm = base_model.forward_features(x_other_tr[i : i + 32])
            f_other_tr.append(base_model.forward_head(fm, pre_logits=True).cpu())
        f_other_tr_t = torch.cat(f_other_tr, dim=0)

    cached = torch.load(DATA_DIR / "feature_cache_aug3.pt", map_location="cpu")
    # Build unified 11-class frozen feature train set (using all 7,233 cached Boletus/lookalike + 3x replicated class 10)
    f_tr_all = torch.cat([cached["f_tr"], f_other_tr_t, f_other_tr_t, f_other_tr_t], dim=0)
    y_tr_all = list(cached["y_tr"]) + list(y_other_tr) * 3
    y_tr_t = torch.tensor(y_tr_all, dtype=torch.long)

    # 3) Cosine Prototype Classifier
    f_tr_norm = F.normalize(f_tr_all, dim=-1)
    f_te_norm = F.normalize(f_te_base, dim=-1)
    protos = []
    for c_idx in range(len(IBERIAN_CLASSES)):
        mask = y_tr_t == c_idx
        centroid = F.normalize(f_tr_norm[mask].mean(dim=0, keepdim=True), dim=-1)
        protos.append(centroid)
    proto_mat = torch.cat(protos, dim=0)  # [11, 1024]
    cos_logits = 15.0 * (f_te_norm @ proto_mat.T)
    cos_m = evaluate_iberian_metrics(y_te, F.softmax(cos_logits, dim=-1).numpy(), IBERIAN_CLASSES, abstain_threshold=0.55)

    # 4) Balanced L2 Linear Probe
    counts = np.bincount(y_tr_t.numpy(), minlength=len(IBERIAN_CLASSES)).astype(np.float32)
    cls_w = torch.tensor(counts.sum() / (len(IBERIAN_CLASSES) * np.maximum(counts, 1.0)), dtype=torch.float32)
    torch.manual_seed(42)
    lin_probe = nn.Linear(1024, len(IBERIAN_CLASSES))
    opt_lp = torch.optim.AdamW(lin_probe.parameters(), lr=2e-3, weight_decay=2e-2)
    dl_f = DataLoader(TensorDataset(f_tr_all, y_tr_t), batch_size=64, shuffle=True)
    for _ in range(35):
        for xb, yb in dl_f:
            opt_lp.zero_grad()
            loss = F.cross_entropy(lin_probe(xb), yb, weight=cls_w)
            loss.backward()
            opt_lp.step()
    with torch.no_grad():
        lp_m = evaluate_iberian_metrics(y_te, F.softmax(lin_probe(f_te_base), dim=-1).numpy(), IBERIAN_CLASSES, abstain_threshold=0.55)

    edible_idxs = [i for i, sp in enumerate(IBERIAN_CLASSES) if sp["category"] in ("edible", "edible_lookalike")]
    danger_idxs = [i for i, sp in enumerate(IBERIAN_CLASSES) if bool(sp.get("is_dangerous"))]

    def _fit_adapter(danger_penalty: float) -> Tuple[Dict[str, Any], Dict[str, float]]:
        torch.manual_seed(42)
        ad = IberianAdapterHead(embed_dim=1024, num_classes=len(IBERIAN_CLASSES), dropout_p=0.30)
        crit = AsymmetricSafetyCrossEntropy(edible_idxs, danger_idxs, danger_to_edible_penalty=danger_penalty)
        opt = torch.optim.AdamW(ad.parameters(), lr=1e-3, weight_decay=1e-2)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=45)
        best_sc = -1e9
        best_st = None
        for _ in range(45):
            ad.train()
            for xb, yb in dl_f:
                opt.zero_grad()
                l = crit(ad(xb, apply_temp=False), yb)
                l.backward()
                opt.step()
            sched.step()
            ad.eval()
            with torch.no_grad():
                vp = F.softmax(ad(f_val_base, apply_temp=False), dim=-1).numpy()
            vm = evaluate_iberian_metrics(y_val, vp, IBERIAN_CLASSES, abstain_threshold=0.55)
            sc = vm["macro_f1_pct"] - 10.0 * vm["toxic_false_edible_count"]
            if sc > best_sc:
                best_sc = sc
                best_st = {k: v.detach().clone() for k, v in ad.state_dict().items()}
        ad.load_state_dict(best_st)
        temp = fit_temperature_scaling(ad, f_val_base, torch.tensor(y_val, dtype=torch.long))
        mp, _ = ad.predict_mc_probs(f_te_base, mc_passes=20)
        mp_np = mp.numpy()
        met = evaluate_iberian_metrics(y_te, mp_np, IBERIAN_CLASSES, abstain_threshold=0.55)
        met["learned_temperature"] = round(temp, 4)
        return met, _calibration_metrics(mp_np, y_te)

    # 5) Standard MLP Uniform CE (1x ablation)
    mlp_1x_m, mlp_1x_cal = _fit_adapter(danger_penalty=1.0)
    mlp_1x_m["calibration"] = mlp_1x_cal

    # 6) Boletáculo Vision v1.0 (head-only: 5x safety penalty)
    head_only_m, head_only_cal = _fit_adapter(danger_penalty=5.0)
    head_only_m["calibration"] = head_only_cal

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_s": round(time.time() - t0, 2),
        "dataset": {
            "total_images": sum(manifest["split_counts"].values()),
            "split_counts": manifest["split_counts"],
            "n_classes": len(IBERIAN_CLASSES),
            "n_retention_anchors": len(retention_recs),
            "class_summary": manifest["class_summary"],
        },
        "models_on_test_n586": {
            "classical_hsv_sobel_logreg": classical_m,
            "zero_shot_fungitastic_2829": zs_m,
            "cosine_prototype_1024d": cos_m,
            "l2_linear_probe_1024d": lp_m,
            "mlp_uniform_ce_1x": mlp_1x_m,
            "boletaculo_vision_head_only": head_only_m,
            "boletaculo_vision_dual_l2sp": dual_m,
            "boletaculo_vision_dual_l2sp_safety_gate": safety_gate_m,
        },
        "forgetting_audit_real_n120": forgetting_real,
        "uncertainty_and_abstention_n586": uncertainty_audit,
        "safety_gate_sweep": gate_sweep,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nBenchmark saved to {OUT_JSON} in {out['elapsed_s']}s")
    for name, m in out["models_on_test_n586"].items():
        print(
            f"  {name:42s} Top1={m['top1_acc_pct']:5.2f}% | F1={m['macro_f1_pct']:5.2f}% | "
            f"B.aereus={m['boletus_aereus_top1_pct']:5.2f}% | Rej={m['toxic_rejection_pct']:5.2f}% (FE={m['toxic_false_edible_count']})"
        )


if __name__ == "__main__":
    main()

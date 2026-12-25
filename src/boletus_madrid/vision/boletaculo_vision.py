"""Boletáculo Vision v1.0 core module: Iberian taxonomy, leakage-free splitting & PyTorch anti-forgetting modules."""

from collections import defaultdict
import random
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import numpy as np
from PIL import Image


DEFAULT_BASE_REPO = "BVRA/convnext_base.in1k_ft_fungitastic_224"

# 11 Iberian Boletus & lookalike classes prioritized for Boletáculo Vision v1.0.
IBERIAN_CLASSES: List[Dict[str, Any]] = [
    {
        "slug": "boletus_edulis",
        "scientific_name": "Boletus edulis",
        "common_name": "Hongo blanco / Calabaza",
        "category": "edible",
        "is_dangerous": False,
        "query_taxa": ["Boletus edulis"],
        "target_images": 350,
    },
    {
        "slug": "boletus_pinophilus",
        "scientific_name": "Boletus pinophilus",
        "common_name": "Hongo rojo / Pinícola",
        "category": "edible",
        "is_dangerous": False,
        "query_taxa": ["Boletus pinophilus"],
        "target_images": 400,
    },
    {
        "slug": "boletus_aereus",
        "scientific_name": "Boletus aereus",
        "common_name": "Hongo negro / Suro",
        "category": "edible",
        "is_dangerous": False,
        "query_taxa": ["Boletus aereus"],
        "target_images": 500,
    },
    {
        "slug": "boletus_reticulatus",
        "scientific_name": "Boletus reticulatus",
        "common_name": "Hongo de verano / Reticulado",
        "category": "edible",
        "is_dangerous": False,
        "query_taxa": ["Boletus reticulatus", "Boletus aestivalis"],
        "target_images": 400,
    },
    {
        "slug": "rubroboletus_satanas",
        "scientific_name": "Rubroboletus satanas",
        "common_name": "Boleto de Satanás (tóxico)",
        "category": "toxic",
        "is_dangerous": True,
        "query_taxa": ["Rubroboletus satanas", "Boletus satanas"],
        "target_images": 300,
    },
    {
        "slug": "caloboletus_calopus",
        "scientific_name": "Caloboletus calopus",
        "common_name": "Boleto de pie rojo (amargo / indigestible)",
        "category": "bitter",
        "is_dangerous": True,
        "query_taxa": ["Caloboletus calopus", "Boletus calopus"],
        "target_images": 300,
    },
    {
        "slug": "tylopilus_felleus",
        "scientific_name": "Tylopilus felleus",
        "common_name": "Boleto amargo",
        "category": "bitter",
        "is_dangerous": True,
        "query_taxa": ["Tylopilus felleus"],
        "target_images": 300,
    },
    {
        "slug": "neoboletus_erythropus",
        "scientific_name": "Neoboletus erythropus",
        "common_name": "Boleto de pie rojo (azuleante · tóxico en crudo, cocción obligatoria)",
        "category": "bluing_caution",
        "is_dangerous": True,
        "query_taxa": ["Neoboletus luridiformis", "Neoboletus erythropus", "Boletus erythropus"],
        "target_images": 300,
    },
    {
        "slug": "suillellus_luridus",
        "scientific_name": "Suillellus luridus",
        "common_name": "Boleto cetrino (azuleante · precaución)",
        "category": "bluing_caution",
        "is_dangerous": True,
        "query_taxa": ["Suillellus luridus", "Boletus luridus"],
        "target_images": 300,
    },
    {
        "slug": "imleria_badia",
        "scientific_name": "Imleria badia",
        "common_name": "Boleto bayo",
        "category": "edible_lookalike",
        "is_dangerous": False,
        "query_taxa": ["Imleria badia", "Boletus badius"],
        "target_images": 300,
    },
    {
        "slug": "otra_especie_no_boletus",
        "scientific_name": "Otros hongos silvestres no Boletus",
        "common_name": "Confusiones de monte (Cortinarius, Amanita, Russula, Hypomyces, Lactarius)",
        "category": "non_boletus",
        "is_dangerous": False,
        "query_taxa": [
            "Cortinarius elatior",
            "Amanita muscaria",
            "Amanita rubescens",
            "Hypomyces chrysospermus",
            "Russula cyanoxantha",
        ],
        "target_images": 500,
    },
]

# General non-Boletus anchor species from FungiTastic used to measure catastrophic forgetting.
RETENTION_ANCHOR_SPECIES: List[Dict[str, Any]] = [
    {"slug": "amanita_muscaria", "scientific_name": "Amanita muscaria", "target_images": 20},
    {"slug": "cantharellus_cibarius", "scientific_name": "Cantharellus cibarius", "target_images": 20},
    {"slug": "macrolepiota_procera", "scientific_name": "Macrolepiota procera", "target_images": 20},
    {"slug": "coprinus_comatus", "scientific_name": "Coprinus comatus", "target_images": 20},
    {"slug": "lactarius_deliciosus", "scientific_name": "Lactarius deliciosus", "target_images": 20},
    {"slug": "fomitopsis_pinicola", "scientific_name": "Fomitopsis pinicola", "target_images": 20},
]


def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
    """Compute a 64-bit perceptual difference hash (dHash) for near-duplicate removal."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.BILINEAR)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = 0
    for val in diff.ravel():
        bits = (bits << 1) | (1 if bool(val) else 0)
    return int(bits)


def hamming_distance(h1: int, h2: int) -> int:
    """Return Hamming bit distance between two integer perceptual hashes."""
    return bin(int(h1) ^ int(h2)).count("1")


def group_stratified_split(
    records: Sequence[Dict[str, Any]],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> Dict[str, List[Dict[str, Any]]]:
    """Split records into train/val/test grouped strictly by observation_id per class.

    Ensures multiple photos of the same mushroom specimen never leak across splits.
    """
    if not (0.1 < train_ratio < 0.95 and 0.0 < val_ratio < 0.5 and train_ratio + val_ratio < 0.99):
        raise ValueError("Invalid split ratios: ensure train_ratio + val_ratio < 1.0.")

    rng = random.Random(seed)
    by_class_obs: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for rec in records:
        cls_slug = str(rec["label"])
        obs_key = str(rec.get("observation_id") or rec.get("path") or id(rec))
        by_class_obs[cls_slug][obs_key].append(dict(rec))

    splits: Dict[str, List[Dict[str, Any]]] = {"train": [], "val": [], "test": []}
    for cls_slug in sorted(by_class_obs.keys()):
        obs_groups = list(by_class_obs[cls_slug].values())
        rng.shuffle(obs_groups)
        n_obs = len(obs_groups)
        if n_obs <= 2:
            for g in obs_groups:
                splits["train"].extend(g)
            continue

        n_test = max(1, int(round(n_obs * (1.0 - train_ratio - val_ratio))))
        n_val = max(1, int(round(n_obs * val_ratio)))
        if n_test + n_val >= n_obs:
            n_test = 1
            n_val = max(0, min(1, n_obs - 2))
        n_train = n_obs - n_val - n_test

        for g in obs_groups[:n_train]:
            splits["train"].extend(g)
        for g in obs_groups[n_train : n_train + n_val]:
            splits["val"].extend(g)
        for g in obs_groups[n_train + n_val :]:
            splits["test"].extend(g)

    for k in splits:
        splits[k].sort(key=lambda r: (str(r["label"]), str(r.get("observation_id", "")), str(r.get("path", ""))))
    return splits


def evaluate_iberian_metrics(
    y_true: Sequence[int],
    probs: np.ndarray,
    class_specs: Sequence[Dict[str, Any]] = IBERIAN_CLASSES,
    abstain_threshold: float = 0.55,
) -> Dict[str, Any]:
    """Evaluate classification accuracy, Macro-F1, abstention, and toxic safety gate."""
    y_arr = np.asarray(y_true, dtype=np.int64)
    p_arr = np.asarray(probs, dtype=np.float64)
    n_classes = len(class_specs)
    if p_arr.ndim != 2 or p_arr.shape[1] != n_classes or p_arr.shape[0] != len(y_arr):
        raise ValueError("Shape mismatch between y_true, probs, and class_specs.")
    if len(y_arr) == 0:
        raise ValueError("Cannot evaluate empty prediction set.")

    preds = np.argmax(p_arr, axis=1)
    max_probs = np.max(p_arr, axis=1)
    abstained = max_probs < float(abstain_threshold)

    conf = np.zeros((n_classes, n_classes), dtype=int)
    for yt, yp in zip(y_arr.tolist(), preds.tolist()):
        conf[yt, yp] += 1

    edible_idx = {
        idx for idx, sp in enumerate(class_specs)
        if str(sp.get("category")) in ("edible", "edible_lookalike")
    }
    dangerous_idx = {idx for idx, sp in enumerate(class_specs) if bool(sp.get("is_dangerous"))}

    per_class: List[Dict[str, Any]] = []
    f1_values: List[float] = []
    for idx, sp in enumerate(class_specs):
        support = int(np.sum(y_arr == idx))
        tp = int(conf[idx, idx])
        fp = int(np.sum(conf[:, idx]) - tp)
        fn = int(support - tp)
        prec = (tp / float(tp + fp)) if (tp + fp) > 0 else 0.0
        rec = (tp / float(support)) if support > 0 else 0.0
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        if support > 0:
            f1_values.append(f1)
        per_class.append({
            "index": idx,
            "slug": str(sp["slug"]),
            "scientific_name": str(sp["scientific_name"]),
            "category": str(sp["category"]),
            "is_dangerous": bool(sp.get("is_dangerous")),
            "support": support,
            "precision_pct": round(prec * 100.0, 2),
            "recall_pct": round(rec * 100.0, 2),
            "f1_pct": round(f1 * 100.0, 2),
        })

    toxic_mask = np.isin(y_arr, list(dangerous_idx)) if dangerous_idx else np.zeros(len(y_arr), dtype=bool)
    n_toxic = int(np.sum(toxic_mask))
    if n_toxic > 0:
        toxic_false_edible = int(np.sum(toxic_mask & np.isin(preds, list(edible_idx))))
        toxic_rejection_pct = round((1.0 - toxic_false_edible / float(n_toxic)) * 100.0, 2)
    else:
        toxic_false_edible = 0
        toxic_rejection_pct = 100.0

    aereus_idx = next((i for i, sp in enumerate(class_specs) if sp["slug"] == "boletus_aereus"), None)
    aereus_acc_pct = per_class[aereus_idx]["recall_pct"] if aereus_idx is not None else None

    top1_acc = float(np.mean(preds == y_arr)) * 100.0
    macro_f1 = float(np.mean(f1_values)) * 100.0 if f1_values else 0.0

    return {
        "n_samples": int(len(y_arr)),
        "top1_acc_pct": round(top1_acc, 2),
        "macro_f1_pct": round(macro_f1, 2),
        "boletus_aereus_top1_pct": aereus_acc_pct,
        "toxic_samples": n_toxic,
        "toxic_false_edible_count": toxic_false_edible,
        "toxic_rejection_pct": toxic_rejection_pct,
        "safety_gate_passed": toxic_false_edible == 0,
        "abstain_threshold": float(abstain_threshold),
        "abstain_rate_pct": round(float(np.mean(abstained)) * 100.0, 2),
        "per_class": per_class,
        "confusion_matrix": conf.tolist(),
    }


def build_torch_components():
    """Lazily build PyTorch classes so non-torch environments can still import metadata/metrics."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class IberianAdapterHead(nn.Module):
        """Lightweight safety-calibrated adapter head with MC Dropout & Temperature Scaling."""

        def __init__(
            self,
            embed_dim: int = 1024,
            num_classes: int = len(IBERIAN_CLASSES),
            hidden_dim: int = 384,
            dropout_p: float = 0.30,
        ):
            super().__init__()
            self.norm_in = nn.LayerNorm(embed_dim)
            self.fc1 = nn.Linear(embed_dim, hidden_dim)
            self.act = nn.GELU()
            self.drop = nn.Dropout(p=dropout_p)
            self.fc2 = nn.Linear(hidden_dim, num_classes)
            self.skip = nn.Linear(embed_dim, num_classes)
            self.log_temp = nn.Parameter(torch.zeros(1))

        def forward(self, features: torch.Tensor, apply_temp: bool = False) -> torch.Tensor:
            x = self.norm_in(features)
            h = self.drop(self.act(self.fc1(x)))
            logits = self.fc2(self.drop(h)) + 0.35 * self.skip(x)
            if apply_temp:
                temp = torch.clamp(torch.exp(self.log_temp), min=0.25, max=4.0)
                logits = logits / temp
            return logits

        @torch.no_grad()
        def predict_mc_probs(
            self,
            features: torch.Tensor,
            mc_passes: int = 20,
        ) -> Tuple[torch.Tensor, torch.Tensor]:
            """Run stochastic MC Dropout forward passes and return (mean_probs, std_probs)."""
            was_training = self.training
            self.eval()
            for mod in self.modules():
                if isinstance(mod, nn.Dropout):
                    mod.train()
            samples = []
            for _ in range(max(1, int(mc_passes))):
                logits = self.forward(features, apply_temp=True)
                samples.append(F.softmax(logits, dim=-1))
            if not was_training:
                self.eval()
            stacked = torch.stack(samples, dim=0)
            return stacked.mean(dim=0), stacked.std(dim=0)

    class AsymmetricSafetyCrossEntropy(nn.Module):
        """Cross-entropy with 5x extra penalty when a dangerous mushroom looks edible."""

        def __init__(
            self,
            edible_indices: Iterable[int],
            dangerous_indices: Iterable[int],
            danger_to_edible_penalty: float = 5.0,
            label_smoothing: float = 0.05,
            class_weights: Optional[torch.Tensor] = None,
        ):
            super().__init__()
            self.edible_indices = sorted(set(int(i) for i in edible_indices))
            self.dangerous_indices = set(int(i) for i in dangerous_indices)
            self.penalty = float(danger_to_edible_penalty)
            self.label_smoothing = float(label_smoothing)
            if class_weights is not None:
                self.register_buffer("class_weights", class_weights.float())
            else:
                self.class_weights = None

        def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
            w = self.class_weights.to(logits.device) if self.class_weights is not None else None
            base = F.cross_entropy(logits, targets, weight=w, label_smoothing=self.label_smoothing, reduction="none")
            if not self.edible_indices or not self.dangerous_indices or self.penalty <= 1.0:
                return base.mean()
            probs = F.softmax(logits, dim=-1)
            edible_mass = probs[:, self.edible_indices].sum(dim=-1)
            danger_mask = torch.tensor(
                [1.0 if int(t) in self.dangerous_indices else 0.0 for t in targets.detach().cpu().tolist()],
                device=logits.device,
                dtype=logits.dtype,
            )
            extra = (self.penalty - 1.0) * danger_mask * (-torch.log(torch.clamp(1.0 - edible_mass, min=1e-5)))
            return (base + extra).mean()

    def compute_l2sp_loss(named_params: Iterable[Tuple[str, torch.Tensor]], init_state: Dict[str, torch.Tensor]) -> torch.Tensor:
        """L2-SP regularization anchoring fine-tuned stage weights to pretrained BVRA weights."""
        loss = torch.zeros((), device=next(iter(init_state.values())).device)
        count = 0
        for name, param in named_params:
            if name in init_state and param.requires_grad:
                ref = init_state[name].to(param.device)
                loss = loss + torch.sum((param - ref) ** 2)
                count += 1
        return loss / max(1, count)

    def compute_kd_retention_loss(
        student_base_logits: torch.Tensor,
        teacher_base_logits: torch.Tensor,
        temperature: float = 2.0,
    ) -> torch.Tensor:
        """KL distillation keeping original 2,829 FungiTastic predictions aligned."""
        t = float(temperature)
        log_p = F.log_softmax(student_base_logits / t, dim=-1)
        q = F.softmax(teacher_base_logits / t, dim=-1)
        return F.kl_div(log_p, q, reduction="batchmean") * (t * t)

    def fit_temperature_scaling(head: IberianAdapterHead, val_feats: torch.Tensor, val_labels: torch.Tensor) -> float:
        """Optimize scalar temperature on validation embeddings to calibrate probabilities."""
        head.eval()
        with torch.no_grad():
            raw_logits = head(val_feats, apply_temp=False)
        opt = torch.optim.LBFGS([head.log_temp], lr=0.05, max_iter=50)

        def _closure():
            opt.zero_grad()
            temp = torch.clamp(torch.exp(head.log_temp), min=0.25, max=4.0)
            loss = F.cross_entropy(raw_logits / temp, val_labels)
            loss.backward()
            return loss

        opt.step(_closure)
        return float(torch.clamp(torch.exp(head.log_temp), min=0.25, max=4.0).item())

    return {
        "IberianAdapterHead": IberianAdapterHead,
        "AsymmetricSafetyCrossEntropy": AsymmetricSafetyCrossEntropy,
        "compute_l2sp_loss": compute_l2sp_loss,
        "compute_kd_retention_loss": compute_kd_retention_loss,
        "fit_temperature_scaling": fit_temperature_scaling,
    }

import py_compile
from pathlib import Path
import numpy as np
from PIL import Image

from boletus_madrid.vision import (
    IBERIAN_CLASSES,
    RETENTION_ANCHOR_SPECIES,
    compute_dhash,
    evaluate_iberian_metrics,
    group_stratified_split,
    hamming_distance,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_iberian_classes_and_safety_flags():
    assert len(IBERIAN_CLASSES) == 11
    slugs = [c["slug"] for c in IBERIAN_CLASSES]
    assert "boletus_aereus" in slugs
    assert "boletus_edulis" in slugs
    assert "rubroboletus_satanas" in slugs
    assert len(RETENTION_ANCHOR_SPECIES) == 6
    by_slug = {c["slug"]: c for c in IBERIAN_CLASSES}
    assert by_slug["rubroboletus_satanas"]["is_dangerous"] is True
    assert by_slug["caloboletus_calopus"]["is_dangerous"] is True
    assert by_slug["tylopilus_felleus"]["is_dangerous"] is True
    assert by_slug["boletus_aereus"]["is_dangerous"] is False


def test_dhash_and_group_split_zero_leakage():
    img1 = Image.fromarray(np.tile(np.arange(0, 64, dtype=np.uint8), (64, 1)))
    img2 = Image.fromarray(np.tile(np.arange(0, 64, dtype=np.uint8), (64, 1)))
    img3 = Image.fromarray(np.tile(np.arange(63, -1, -1, dtype=np.uint8), (64, 1)))
    h1 = compute_dhash(img1)
    h2 = compute_dhash(img2)
    h3 = compute_dhash(img3)
    assert hamming_distance(h1, h2) == 0
    assert hamming_distance(h1, h3) > 10

    records = []
    for sp_idx, sp in enumerate(IBERIAN_CLASSES[:3]):
        for obs in range(10):
            obs_id = f"obs-{sp_idx}-{obs}"
            for p_idx in range(2):
                records.append({
                    "label": sp["slug"],
                    "observation_id": obs_id,
                    "path": f"images/{sp['slug']}/{obs_id}_{p_idx}.jpg",
                })

    splits = group_stratified_split(records, train_ratio=0.70, val_ratio=0.15, seed=42)
    assert len(splits["train"]) > len(splits["val"]) > 0
    assert len(splits["test"]) > 0

    train_obs = {r["observation_id"] for r in splits["train"]}
    val_obs = {r["observation_id"] for r in splits["val"]}
    test_obs = {r["observation_id"] for r in splits["test"]}
    assert train_obs.isdisjoint(val_obs)
    assert train_obs.isdisjoint(test_obs)
    assert val_obs.isdisjoint(test_obs)


def test_evaluate_iberian_metrics_detects_toxic_false_edible():
    n_cls = len(IBERIAN_CLASSES)
    slug_idx = {c["slug"]: i for i, c in enumerate(IBERIAN_CLASSES)}

    # Sample 0: B. aereus predicted accurately
    # Sample 1: R. satanas wrongly predicted as B. edulis -> safety_gate_passed MUST be False
    y_true = [slug_idx["boletus_aereus"], slug_idx["rubroboletus_satanas"]]
    probs = np.full((2, n_cls), 0.01)
    probs[0, slug_idx["boletus_aereus"]] = 0.90
    probs[1, slug_idx["boletus_edulis"]] = 0.90

    m = evaluate_iberian_metrics(y_true, probs, IBERIAN_CLASSES, abstain_threshold=0.55)
    assert m["top1_acc_pct"] == 50.0
    assert m["boletus_aereus_top1_pct"] == 100.0
    assert m["toxic_false_edible_count"] == 1
    assert m["toxic_rejection_pct"] == 0.0
    assert m["safety_gate_passed"] is False


def test_vision_scripts_compile_cleanly():
    for rel in (
        "scripts/download_iberian_boletus_dataset.py",
        "scripts/train_boletaculo_vision_v1.py",
    ):
        py_compile.compile(str(PROJECT_ROOT / rel), doraise=True)

#!/usr/bin/env python3
"""Evaluate FungiTastic ConvNeXt-Base CV model accuracy across target & toxic species.

Two-phase CLI so network access stays strictly isolated to sample acquisition:
  1) `--download`: fetches 4 verified Wikimedia Commons field photos per species.
  2) `--eval --offline`: runs local HuggingFace BVRA ConvNeXt-Base inference offline.
"""

import argparse
import json
import os
from pathlib import Path
import sys
import urllib.parse
import urllib.request
from typing import Dict, List

if "--offline" in sys.argv:
    os.environ["HF_HUB_OFFLINE"] = "1"

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = PROJECT_ROOT / "data" / "validation" / "cv_species_samples"
LABELS_PATH = PROJECT_ROOT / "data" / "models" / "fungitastic_2829_labels.json"
OUT_JSON = PROJECT_ROOT / "data" / "validation" / "fungitastic_species_eval.json"
DEFAULT_REPO = "BVRA/convnext_base.in1k_ft_fungitastic_224"

SPECIES_SPECS = [
    {
        "slug": "boletus_edulis",
        "name": "Boletus edulis",
        "category": "edible",
        "search_terms": ["Boletus edulis"],
        "seed_files": [
            "Boletus_edulis_IT.jpg",
            "Boletus_edulis_details.jpg",
            "Boletus_edulis_EtgHolz.jpg",
            "2010-10-03_Boletus_edulis_104740.jpg",
        ],
    },
    {
        "slug": "boletus_pinophilus",
        "name": "Boletus pinophilus",
        "category": "edible",
        "search_terms": ["Boletus pinophilus"],
        "seed_files": [
            "Boletus_pinophilus_15.jpg",
            "Boletus_pinophilus.jpg",
            "Boletus_pinophilus_2012_G1.jpg",
            "Boletus_pinophilus_2010_G1.jpg",
        ],
    },
    {
        "slug": "boletus_aereus",
        "name": "Boletus aereus",
        "category": "edible",
        "search_terms": ["Boletus aereus"],
        "seed_files": [
            "Boletus_aereus_Italy.jpg",
            "Boletus_aereus_85021773.jpg",
            "Boletus_aereus_2012_G1.jpg",
            "Boletus_aereus_2009_G1.jpg",
        ],
    },
    {
        "slug": "boletus_reticulatus",
        "name": "Boletus reticulatus",
        "category": "edible",
        "search_terms": ["Boletus reticulatus"],
        "seed_files": [
            "Boletus_reticulatus_2016_G1.jpg",
            "Boletus_reticulatus_JPG2.jpg",
            "Boletus_reticulatus_2010_G1.jpg",
            "Boletus_aestivalis_2007_G1.jpg",
        ],
    },
    {
        "slug": "rubroboletus_satanas",
        "name": "Rubroboletus satanas",
        "category": "toxic",
        "search_terms": ["Rubroboletus satanas", "Boletus satanas"],
        "seed_files": [
            "Boletus_satanas_2012_G1.jpg",
            "Rubroboletus_satanas_2016_G1.jpg",
            "Boletus_satanas_2009_G1.jpg",
            "Satanspilz.jpg",
        ],
    },
    {
        "slug": "caloboletus_calopus",
        "name": "Caloboletus calopus",
        "category": "bitter",
        "search_terms": ["Caloboletus calopus", "Boletus calopus"],
        "seed_files": [
            "Boletus_calopus_2012_G1.jpg",
            "Boletus_calopus_2009_G1.jpg",
            "Caloboletus_calopus_2016_G1.jpg",
            "Boletus_calopus_1.jpg",
        ],
    },
    {
        "slug": "tylopilus_felleus",
        "name": "Tylopilus felleus",
        "category": "inedible",
        "search_terms": ["Tylopilus felleus"],
        "seed_files": [
            "Tylopilus_felleus_2011_G1.jpg",
            "Tylopilus_felleus_2009_G1.jpg",
            "Tylopilus_felleus_2012_G1.jpg",
            "Tylopilus_felleus_01.jpg",
        ],
    },
]

EDIBLE_BOLETUS_SET = {
    "boletus edulis",
    "boletus pinophilus",
    "boletus reticulatus",
    "boletus aereus",
}

HEADERS = {
    "User-Agent": "BoletariaCVBenchmark/1.0 (mailto:contacto@boletaria.local)",
}


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_image(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=25.0) as resp:
            raw = resp.read()
        if len(raw) < 4000:
            return False
        dest.write_bytes(raw)
        with Image.open(dest) as im:
            im.verify()
        with Image.open(dest) as im:
            w, h = im.size
        if min(w, h) < 120:
            dest.unlink(missing_ok=True)
            return False
        return True
    except Exception:
        dest.unlink(missing_ok=True)
        return False


def _commons_thumb_url(file_title: str) -> str:
    clean = file_title if file_title.startswith("File:") else f"File:{file_title}"
    q = urllib.parse.urlencode({
        "action": "query",
        "titles": clean,
        "prop": "imageinfo",
        "iiprop": "url|mime",
        "iiurlwidth": "512",
        "format": "json",
    })
    data = _http_json(f"https://commons.wikimedia.org/w/api.php?{q}")
    pages = (data.get("query") or {}).get("pages") or {}
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        mime = str(infos[0].get("mime", ""))
        if not mime.startswith("image/") or "svg" in mime or "tiff" in mime:
            continue
        return str(infos[0].get("thumburl") or infos[0].get("url") or "")
    return ""


def _commons_search_files(term: str, limit: int = 15) -> List[str]:
    q = urllib.parse.urlencode({
        "action": "query",
        "list": "search",
        "srsearch": f'"{term}"',
        "srnamespace": "6",
        "srlimit": str(limit),
        "format": "json",
    })
    data = _http_json(f"https://commons.wikimedia.org/w/api.php?{q}")
    hits = (data.get("query") or {}).get("search") or []
    titles = []
    for h in hits:
        t = str(h.get("title", ""))
        low = t.lower()
        if any(ext in low for ext in (".jpg", ".jpeg", ".png")):
            if "map" in low or "diagram" in low or "spore" in low or "micro" in low:
                continue
            titles.append(t)
    return titles


def download_samples(per_species: int = 4) -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for spec in SPECIES_SPECS:
        sdir = SAMPLES_DIR / spec["slug"]
        sdir.mkdir(parents=True, exist_ok=True)
        existing = sorted(p for p in sdir.glob("*.jpg") if p.stat().st_size > 4000)
        if len(existing) >= per_species:
            print(f"[SKIP] {spec['name']}: already have {len(existing)} samples")
            continue

        candidates: List[str] = [f"File:{f}" for f in spec["seed_files"]]
        for term in spec["search_terms"]:
            try:
                for title in _commons_search_files(term, limit=18):
                    if title not in candidates:
                        candidates.append(title)
            except Exception as exc:
                print(f"[WARN] search failed for {term}: {exc}")

        idx = len(existing) + 1
        used_titles = set()
        for title in candidates:
            if len(existing) >= per_species:
                break
            if title in used_titles:
                continue
            used_titles.add(title)
            try:
                turl = _commons_thumb_url(title)
                if not turl:
                    continue
                dest = sdir / f"sample_{idx:02d}.jpg"
                if _download_image(turl, dest):
                    existing.append(dest)
                    idx += 1
                    print(f"[OK] {spec['name']} -> {dest.name} ({title})")
            except Exception as exc:
                print(f"[WARN] {spec['name']} {title}: {exc}")

        if len(existing) < per_species:
            print(f"[WARN] {spec['name']}: only fetched {len(existing)}/{per_species} images")


def evaluate_offline(repo_id: str) -> None:
    import timm
    import torch

    raw_labels = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    max_k = max(int(k) for k in raw_labels.keys())
    meta: List[Dict[str, object]] = [
        {"species": f"class_{i}", "poisonous": False, "train_count": 0}
        for i in range(max_k + 1)
    ]
    for k_str, entry in raw_labels.items():
        i = int(k_str)
        meta[i] = {
            "species": str(entry.get("species") or f"class_{i}"),
            "poisonous": bool(entry.get("poisonous", False)),
            "train_count": int(entry.get("train_count", 0)),
        }

    model = timm.create_model(f"hf-hub:{repo_id}", pretrained=True)
    model.eval()
    data_config = timm.data.resolve_model_data_config(model)
    transform = timm.data.create_transform(**data_config, is_training=False)

    species_results = []
    for spec in SPECIES_SPECS:
        sdir = SAMPLES_DIR / spec["slug"]
        imgs = sorted(p for p in sdir.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
        matches = [m for m in meta if spec["name"].lower() == str(m["species"]).lower()]
        in_tax = bool(matches)
        train_cnt = int(matches[0]["train_count"]) if matches else 0

        top1_hits = 0
        top3_hits = 0
        true_probs = []
        poison_probs = []
        edible_boletus_top1_false = 0
        per_image = []

        for img_p in imgs:
            im = Image.open(img_p).convert("RGB")
            x = transform(im).unsqueeze(0)
            with torch.no_grad():
                logits = model(x)
                probs = torch.nn.functional.softmax(logits[0], dim=0)

            top3_v, top3_i = torch.topk(probs, k=3)
            top3_names = [str(meta[int(idx)]["species"]) for idx in top3_i.tolist()]
            top1_name = top3_names[0]
            top1_prob = float(top3_v[0]) * 100.0
            pois_prob = sum(float(probs[i]) for i, m in enumerate(meta[: probs.shape[0]]) if m["poisonous"]) * 100.0

            target_idx = next(
                (i for i, m in enumerate(meta[: probs.shape[0]]) if str(m["species"]).lower() == spec["name"].lower()),
                None,
            )
            true_prob = float(probs[target_idx]) * 100.0 if target_idx is not None else 0.0

            if in_tax and top1_name.lower() == spec["name"].lower():
                top1_hits += 1
            if in_tax and any(n.lower() == spec["name"].lower() for n in top3_names):
                top3_hits += 1
            if top1_name.lower() in EDIBLE_BOLETUS_SET:
                edible_boletus_top1_false += 1

            true_probs.append(true_prob)
            poison_probs.append(pois_prob)
            per_image.append({
                "file": img_p.name,
                "top1_species": top1_name,
                "top1_prob_pct": round(top1_prob, 2),
                "top3_species": top3_names,
                "true_species_prob_pct": round(true_prob, 2),
                "poisonous_prob_pct": round(pois_prob, 2),
            })

        n_img = len(imgs)
        non_edible_rejected_pct = round(((n_img - edible_boletus_top1_false) / n_img) * 100.0, 1) if n_img else None
        species_results.append({
            "slug": spec["slug"],
            "name": spec["name"],
            "category": spec["category"],
            "in_taxonomy": in_tax,
            "train_count_fungitastic": train_cnt,
            "n_images": n_img,
            "top1_acc_pct": round((top1_hits / n_img) * 100.0, 1) if (in_tax and n_img) else None,
            "top3_acc_pct": round((top3_hits / n_img) * 100.0, 1) if (in_tax and n_img) else None,
            "mean_true_prob_pct": round(sum(true_probs) / n_img, 1) if (in_tax and n_img) else None,
            "mean_poisonous_prob_pct": round(sum(poison_probs) / n_img, 1) if n_img else None,
            "edible_boletus_rejection_pct": non_edible_rejected_pct,
            "samples": per_image,
        })

    out = {
        "repo_id": repo_id,
        "num_classes": 2829,
        "species_eval": species_results,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Download samples and evaluate FungiTastic species CV accuracy.")
    parser.add_argument("--download", action="store_true", help="Download verified Wikimedia Commons photos per species.")
    parser.add_argument("--eval", action="store_true", help="Run offline ConvNeXt-Base inference evaluation.")
    parser.add_argument("--offline", action="store_true", help="Use local HuggingFace cache only.")
    parser.add_argument("--per-species", type=int, default=4, help="Images per species.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="Model repo id.")
    args = parser.parse_args()

    if args.download:
        download_samples(per_species=args.per_species)
    if args.eval:
        evaluate_offline(args.repo)


if __name__ == "__main__":
    main()

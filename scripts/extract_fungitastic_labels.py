#!/usr/bin/env python3
"""Extract lightweight category_id -> species + toxicity lookup JSON from FungiTastic-Train.csv."""

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys
import zipfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = PROJECT_ROOT / "data" / "models" / "fungitastic_2829_labels.json"


def _iter_rows(src_path: Path):
    if src_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(src_path, "r") as zf:
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if not csv_names:
                raise FileNotFoundError(f"No .csv inside {src_path}")
            with zf.open(csv_names[0], "r") as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace"))
                for row in reader:
                    yield row
    else:
        with src_path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                yield row


def main():
    parser = argparse.ArgumentParser(description="Extract FungiTastic species & toxicity dictionary.")
    parser.add_argument("input_path", help="Path to FungiTastic-Train.csv or .zip")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output compact JSON path.")
    args = parser.parse_args()

    src = Path(args.input_path).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Input file not found: {src}")

    categories = {}
    counts = Counter()
    total_rows = 0

    for row in _iter_rows(src):
        total_rows += 1
        cid_raw = (row.get("category_id") or "").strip()
        if not cid_raw:
            continue
        try:
            cid = int(float(cid_raw))
        except ValueError:
            continue
        counts[cid] += 1
        if cid not in categories:
            pois_raw = (row.get("poisonous") or "0").strip()
            try:
                poisonous = int(float(pois_raw)) == 1
            except ValueError:
                poisonous = pois_raw.lower() in ("true", "1", "yes")
            categories[cid] = {
                "category_id": cid,
                "species": (row.get("species") or "").strip(),
                "scientific_name": (row.get("scientificName") or "").strip(),
                "genus": (row.get("genus") or "").strip(),
                "family": (row.get("family") or "").strip(),
                "poisonous": poisonous,
            }

    if not categories:
        raise RuntimeError("No category_id records extracted!")

    max_id = max(categories.keys())
    min_id = min(categories.keys())
    missing_ids = [i for i in range(0, max_id + 1) if i not in categories]

    ordered = {}
    for cid in sorted(categories.keys()):
        entry = dict(categories[cid])
        entry["train_count"] = int(counts[cid])
        ordered[str(cid)] = entry

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"Extracted {len(ordered)} categories from {total_rows} rows -> {out_path} "
        f"({out_path.stat().st_size // 1024} KB)"
    )
    print(f"ID range: {min_id}..{max_id} | missing IDs in 0..{max_id}: {len(missing_ids)} {missing_ids[:10]}")
    for check_id in (182, 183, 184):
        print(f"  ID {check_id}: {ordered.get(str(check_id))}")
    boleti = [v for v in ordered.values() if v["genus"] in ("Boletus", "Rubroboletus", "Caloboletus", "Tylopilus")]
    print(f"Key boletes found in metadata ({len(boleti)}):")
    for b in sorted(boleti, key=lambda x: x["category_id"])[:15]:
        print(f"  [{b['category_id']}] {b['species']} (poisonous={b['poisonous']}, n={b['train_count']})")


if __name__ == "__main__":
    main()

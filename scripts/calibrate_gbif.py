#!/usr/bin/env python3
"""Evaluate model ROC-AUC and limiting-factor diagnostics against GBIF or field occurrence JSON."""

import argparse
import json
from pathlib import Path

from boletus_madrid.config import DATA_DIR
from boletus_madrid.model.calibration import evaluate_occurrences
from boletus_madrid.model.engine import MultiZoneEngine


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate/validate Boletus model against historical occurrences.")
    parser.add_argument(
        "--input",
        type=Path,
        default=DATA_DIR / "validation" / "gbif_boletus_madrid.json",
        help="Path to occurrences JSON list.",
    )
    parser.add_argument("--species", default="edulis", choices=["edulis", "pinophilus", "aereus", "reticulatus"])
    parser.add_argument("--live", action="store_true", help="Use live Open-Meteo archive weather for each date.")
    args = parser.parse_args()

    if not args.input.exists():
        raise SystemExit(
            f"Archivo no encontrado: {args.input}. Descárgalo primero con:\n"
            "  PYTHONPATH=src python3 scripts/fetch_ign_wcs.py --gbif"
        )

    with open(args.input, "r", encoding="utf-8") as f:
        occurrences = json.load(f)

    engine = MultiZoneEngine()
    report = evaluate_occurrences(engine, occurrences, species=args.species, use_live_weather=args.live)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

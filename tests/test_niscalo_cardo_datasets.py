"""Offline unit tests for Wave 1A open datasets & Vision collectors (Níscalo & Seta de cardo)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import fetch_niscalo_cardo_open_data as occ_mod
import fetch_vision_niscalo_cardo_open as vis_mod


# --------------------------------------------------------------------------- 1. License segregation
@pytest.mark.parametrize(
    "raw_lic,expected",
    [
        ("CC0_1_0", True),
        ("CC_BY_4_0", True),
        ("https://creativecommons.org/publicdomain/zero/1.0/", True),
        ("https://creativecommons.org/licenses/by/4.0/", True),
        ("CC_BY_NC_4_0", False),
        ("https://creativecommons.org/licenses/by-nc/4.0/", False),
        ("https://creativecommons.org/licenses/by-nc-sa/4.0/", False),
        ("https://creativecommons.org/licenses/by-sa/4.0/", False),
        ("https://creativecommons.org/licenses/by-nd/4.0/", False),
        ("All Rights Reserved", False),
        ("", False),
        (None, False),
    ],
)
def test_occurrence_license_segregation(raw_lic, expected):
    assert occ_mod.is_open_commercial_license(raw_lic) is expected


@pytest.mark.parametrize(
    "lic_short,lic_url,allow_sa,expected_ok,expected_tag",
    [
        ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/", False, True, "CC0"),
        ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/", False, True, "CC_BY"),
        ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/", False, False, "REJECTED_NC_OR_RESTRICTED"),
        ("CC BY-NC-SA 4.0", "", False, False, "REJECTED_NC_OR_RESTRICTED"),
        ("CC BY-ND 4.0", "", False, False, "REJECTED_NC_OR_RESTRICTED"),
        ("All rights reserved", "", False, False, "REJECTED_NC_OR_RESTRICTED"),
        ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/", False, False, "CC_BY_SA"),
        ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/", True, True, "CC_BY_SA"),
        ("", "", False, False, "REJECTED_UNKNOWN"),
    ],
)
def test_photo_level_regex_license_verifier(lic_short, lic_url, allow_sa, expected_ok, expected_tag):
    ok, tag = vis_mod.verify_photo_license(lic_short, lic_url, allow_cc_by_sa=allow_sa)
    assert ok is expected_ok
    assert tag == expected_tag


# --------------------------------------------------------------------------- 2. iNaturalist tagging & --no-inat toggle
def test_inaturalist_detection_and_no_inat_filter():
    # Occurrence-level detection covers both known UUIDs and text/media cues
    assert occ_mod.is_inaturalist_record({"datasetKey": "50c9509d-22c7-4a22-a47d-8c48425ef4a7"})
    assert occ_mod.is_inaturalist_record({"datasetKey": "50c9509d-22c1-447f-beba-402ec67b7f5f"})
    assert occ_mod.is_inaturalist_record({"datasetName": "iNaturalist Research-grade Observations"})
    assert occ_mod.is_inaturalist_record({"media": [{"identifier": "https://inaturalist-open-data.s3.amazonaws.com/photos/1/medium.jpg"}]})
    assert not occ_mod.is_inaturalist_record({"datasetKey": "7a3679ef-5582-4aaa-81f0-8c2545cafc81", "datasetName": "Pl@ntNet observations"})

    # Vision source platform tagging & --no-inat filter
    assert vis_mod.classify_gbif_source_platform({"datasetKey": "50c9509d-22c7-4a22-a47d-8c48425ef4a7"}) == "inaturalist"
    assert vis_mod.classify_gbif_source_platform({"datasetKey": "058a6684-fbe4-416b-b247-accee284027d"}, "https://example.org/p.jpg") == "gbif_other"

    mixed = [
        {"photo_id": "1", "source_platform": "wikimedia"},
        {"photo_id": "2", "source_platform": "gbif_other"},
        {"photo_id": "3", "source_platform": "inaturalist"},
    ]
    strict = vis_mod.filter_records_by_inat_policy(mixed, include_inat=False)
    assert [r["photo_id"] for r in strict] == ["1", "2"]
    with_inat = vis_mod.filter_records_by_inat_policy(mixed, include_inat=True)
    assert [r["photo_id"] for r in with_inat] == ["1", "2", "3"]


# --------------------------------------------------------------------------- 3. Wild European Pleurotus eryngii filter
def test_wild_european_pleurotus_eryngii_filter():
    wild_es = {
        "countryCode": "ES",
        "continent": "EUROPE",
        "basisOfRecord": "HUMAN_OBSERVATION",
        "locality": "Pastizal calizo de Cabrejas del Pinar, Soria",
    }
    assert occ_mod.is_wild_european_cardo(wild_es) is True
    assert vis_mod.is_wild_european_cardo_photo("Pleurotus eryngii en pastizal de Soria.jpg", country_code="ES", continent="EUROPE", basis_of_record="HUMAN_OBSERVATION") is True

    # Non-European rejected
    assert occ_mod.is_wild_european_cardo(dict(wild_es, countryCode="US", continent="NORTH_AMERICA")) is False
    assert vis_mod.is_wild_european_cardo_photo("Pleurotus eryngii.jpg", country_code="JP", continent="ASIA") is False

    # Cultivated / managed / store-bought rejected
    assert occ_mod.is_wild_european_cardo(dict(wild_es, establishmentMeans="CULTIVATED")) is False
    assert occ_mod.is_wild_european_cardo(dict(wild_es, occurrenceRemarks="Comprado en supermercado")) is False
    assert vis_mod.is_wild_european_cardo_photo("File:King oyster mushroom sliced in pan.jpg") is False
    assert vis_mod.is_wild_european_cardo_photo("File:Pleurotus eryngii supermarket tray.jpg") is False
    assert vis_mod.is_wild_european_cardo_photo("File:Pleurotus eryngii grow kit indoor.jpg") is False


# --------------------------------------------------------------------------- 4. 8-zone bbox, season & spatial_250m tagging
def test_zone_bbox_and_record_normalization():
    bboxes = occ_mod.load_zone_bboxes()
    assert len(bboxes) == 11
    expected_zones = {
        "guadarrama_lozoya",
        "alto_guadarrama",
        "sierra_rincon",
        "sierra_oeste",
        "soria_pinar_grande",
        "soria_urbion",
        "segovia_montes",
        "avila_gredos",
        "cantalojas_galve",
        "burgos_pinares",
        "rioja_cameros",
    }
    assert set(bboxes.keys()) == expected_zones

    # Center of each configured zone maps back to itself
    for zid, b in bboxes.items():
        lon_c = 0.5 * (b["min_lon"] + b["max_lon"])
        lat_c = 0.5 * (b["min_lat"] + b["max_lat"])
        assert occ_mod.assign_zone_id(lon_c, lat_c, bboxes) == zid

    # Point outside all 8 zones returns None
    assert occ_mod.assign_zone_id(-0.5, 39.5, bboxes) is None

    # Full normalization check (spring cardo inside soria_pinar_grande, CC BY 4.0, <=250m)
    raw = {
        "key": 999001,
        "decimalLatitude": 41.82,
        "decimalLongitude": -2.88,
        "coordinateUncertaintyInMeters": 120.0,
        "eventDate": "2024-04-18",
        "year": 2024,
        "month": 4,
        "day": 18,
        "countryCode": "ES",
        "continent": "EUROPE",
        "basisOfRecord": "HUMAN_OBSERVATION",
        "license": "CC_BY_4_0",
        "datasetKey": "058a6684-fbe4-416b-b247-accee284027d",
        "datasetName": "SIM Iberian Mycological Society",
    }
    norm = occ_mod.normalize_gbif_occurrence(raw, "cardo", "Pleurotus eryngii", 9075265, bboxes)
    assert norm is not None
    assert norm["zone_id"] == "soria_pinar_grande"
    assert norm["season"] == "spring"
    assert norm["spatial_250m"] is True
    assert norm["is_open_commercial"] is True
    assert norm["is_inaturalist"] is False

    # Anthos CC BY-NC plant record is flagged eval-only (not open commercial)
    raw_anthos = {
        "key": 999002,
        "decimalLatitude": 40.88,
        "decimalLongitude": -3.82,
        "coordinateUncertaintyInMeters": 500.0,
        "eventDate": "2022-07-05",
        "year": 2022,
        "month": 7,
        "day": 5,
        "countryCode": "ES",
        "basisOfRecord": "HUMAN_OBSERVATION",
        "license": "CC_BY_NC_4_0",
        "datasetKey": "4cf3eec1-b902-40c9-b15b-05c5fe5928b6",
        "datasetName": "CSIC-Real Jardín Botánico-Anthos",
    }
    norm_a = occ_mod.normalize_gbif_occurrence(raw_anthos, "host_cardo", "Eryngium campestre", 3034426, bboxes)
    assert norm_a is not None
    assert norm_a["zone_id"] == "guadarrama_lozoya"
    assert norm_a["season"] == "other"
    assert norm_a["spatial_250m"] is False
    assert norm_a["is_open_commercial"] is False
    assert norm_a["is_anthos"] is True


# --------------------------------------------------------------------------- 5. Vision class safety, author split & dHash dedup
def test_vision_safety_registry_author_split_and_dhash():
    by_slug = {c["slug"]: c for c in vis_mod.VISION_CLASSES}
    assert by_slug["niscalo"]["is_dangerous"] is False
    assert by_slug["cardo"]["is_dangerous"] is False
    assert by_slug["cardo"]["wild_europe_only"] is True
    for danger_slug in ("lactarius_toxico", "clitocybe_mortal", "entoloma_sinuatum", "omphalotus_olearius"):
        assert by_slug[danger_slug]["is_dangerous"] is True
    assert "Clitocybe rivulosa" in by_slug["clitocybe_mortal"]["species"]
    assert "Clitocybe dealbata" in by_slug["clitocybe_mortal"]["species"]

    # Author-grouped split must have zero author leakage across train/val/test
    recs = [{"photo_id": f"p{i}", "author": f"auth_{i % 25}", "class_slug": "cardo"} for i in range(100)]
    splits = vis_mod.split_by_author(recs)
    tr_a = {r["author"] for r in splits["train"]}
    va_a = {r["author"] for r in splits["val"]}
    te_a = {r["author"] for r in splits["test"]}
    assert tr_a.isdisjoint(va_a) and tr_a.isdisjoint(te_a) and va_a.isdisjoint(te_a)
    assert sum(len(v) for v in splits.values()) == 100

    # dHash near-duplicate removal
    grad = np.tile(np.linspace(0, 255, 64, dtype=np.uint8), (64, 1))
    im1 = Image.fromarray(grad, mode="L").convert("RGB")
    im2 = Image.fromarray(np.clip(grad.astype(int) + 2, 0, 255).astype(np.uint8), mode="L").convert("RGB")
    im3 = Image.fromarray(255 - grad, mode="L").convert("RGB")
    h1, h2, h3 = vis_mod.compute_dhash(im1), vis_mod.compute_dhash(im2), vis_mod.compute_dhash(im3)
    assert vis_mod.hamming_distance(h1, h2) <= 4
    assert vis_mod.hamming_distance(h1, h3) > 10
    deduped = vis_mod.deduplicate_by_dhash(
        [
            {"photo_id": "a", "class_slug": "niscalo", "dhash": h1},
            {"photo_id": "b", "class_slug": "niscalo", "dhash": h2},
            {"photo_id": "c", "class_slug": "niscalo", "dhash": h3},
        ]
    )
    assert [r["photo_id"] for r in deduped] == ["a", "c"]


# --------------------------------------------------------------------------- 6. Live-collected artifact integrity (if present)
def test_collected_artifacts_integrity_if_present():
    open_path = ROOT / "data" / "raw" / "niscalo_cardo_occurrences_open.json"
    eval_path = ROOT / "data" / "raw" / "niscalo_cardo_occurrences_eval_all.json"
    audit_path = ROOT / "data" / "validation" / "niscalo_cardo_dataset_audit.json"
    vis_audit_path = ROOT / "data" / "validation" / "vision_niscalo_cardo_audit.json"

    if open_path.exists():
        rows = json.loads(open_path.read_text(encoding="utf-8"))
        assert len(rows) > 0
        assert all(r["is_open_commercial"] is True for r in rows)
        assert all(r["license"] in ("CC0_1_0", "CC_BY_4_0") for r in rows)

    if eval_path.exists():
        payload = json.loads(eval_path.read_text(encoding="utf-8"))
        assert payload["eval_only"] is True

    if audit_path.exists():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        assert "collected_open_commercial" in audit
        assert "collected_eval_all" in audit
        assert "gbif_universe_counts_2010_2026" in audit

    if vis_audit_path.exists():
        va = json.loads(vis_audit_path.read_text(encoding="utf-8"))
        assert set(va["classes"].keys()) == {c["slug"] for c in vis_mod.VISION_CLASSES}

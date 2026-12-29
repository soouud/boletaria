#!/usr/bin/env python3
"""Open-license Vision dataset collector & auditor for Níscalo, Seta de cardo & toxic lookalikes.

Designed for Boletáculo Vision v3 commercial readiness with an explicit iNaturalist toggle:
  - `--no-inat` (default): strictly Wikimedia Commons (CC0 / CC BY) + non-iNaturalist GBIF media (CC0 / CC BY)
  - `--include-inat`: additionally includes iNaturalist Open Data (S3 CC0 / CC BY), tagged
    `source_platform: "inaturalist"` in the manifest and written to a separate `creditos_inat.csv`
    so toggling iNaturalist later requires zero re-collection.
  - `--audit-only`: runs lightweight API metadata/count checks across Wikimedia Commons, non-iNat GBIF,
    and iNaturalist GBIF without downloading JPEGs, saving `data/validation/vision_niscalo_cardo_audit.json`.

Usage:
    PYTHONPATH=src python3 scripts/fetch_vision_niscalo_cardo_open.py --audit-only
    PYTHONPATH=src python3 scripts/fetch_vision_niscalo_cardo_open.py --no-inat --max-per-class 300
    PYTHONPATH=src python3 scripts/fetch_vision_niscalo_cardo_open.py --include-inat --max-per-class 400
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import numpy as np
from PIL import Image
import requests
from requests.adapters import HTTPAdapter

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "data" / "raw" / "vision_niscalo_cardo_open"
AUDIT_OUT = ROOT / "data" / "validation" / "vision_niscalo_cardo_audit.json"

GBIF_SEARCH_URL = "https://api.gbif.org/v1/occurrence/search"
COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "BoletariaVisionOpenCurator/1.0 (+https://boletaria.es; research@boletaria.es)"
SEED = 20261229

INAT_DATASET_KEYS: Set[str] = {
    "50c9509d-22c7-4a22-a47d-8c48425ef4a7",
    "50c9509d-22c1-447f-beba-402ec67b7f5f",
}

WILD_EUROPE_COUNTRIES: Set[str] = {
    "ES", "PT", "FR", "IT", "GR", "DE", "AT", "CH", "HR", "SI", "HU", "RO", "BG", "CZ", "SK", "PL", "BE", "NL", "GB",
}

# Vision v3 class registry for Níscalo + Seta de cardo + critical toxic lookalikes
VISION_CLASSES: List[Dict[str, Any]] = [
    {
        "slug": "niscalo",
        "common_name": "Níscalo / Mízcalo / Robellón",
        "category": "edible",
        "is_dangerous": False,
        "species": ["Lactarius deliciosus", "Lactarius sanguifluus", "Lactarius vinosus"],
        "commons_categories": ["Lactarius deliciosus", "Lactarius sanguifluus", "Lactarius vinosus"],
        "wild_europe_only": False,
    },
    {
        "slug": "cardo",
        "common_name": "Seta de cardo",
        "category": "edible",
        "is_dangerous": False,
        "species": ["Pleurotus eryngii"],
        "commons_categories": ["Pleurotus eryngii"],
        "wild_europe_only": True,
    },
    {
        "slug": "lactarius_toxico",
        "common_name": "Falsos níscalos tóxicos / acres",
        "category": "toxic",
        "is_dangerous": True,
        "species": [
            "Lactarius torminosus",
            "Lactarius chrysorrheus",
            "Lactarius zonarius",
            "Lactarius pubescens",
            "Lactarius controversus",
        ],
        "commons_categories": [
            "Lactarius torminosus",
            "Lactarius chrysorrheus",
            "Lactarius zonarius",
            "Lactarius pubescens",
            "Lactarius controversus",
        ],
        "wild_europe_only": False,
    },
    {
        "slug": "clitocybe_mortal",
        "common_name": "Clitocybe blanco mortal de pradera (muscarínico)",
        "category": "toxic",
        "is_dangerous": True,
        "species": [
            "Clitocybe rivulosa",
            "Clitocybe dealbata",
            "Clitocybe phyllophila",
            "Clitocybe candicans",
        ],
        "commons_categories": [
            "Clitocybe rivulosa",
            "Clitocybe dealbata",
            "Clitocybe phyllophila",
            "Clitocybe candicans",
        ],
        "wild_europe_only": False,
    },
    {
        "slug": "entoloma_sinuatum",
        "common_name": "Seta engañosa / Pérfido (tóxica)",
        "category": "toxic",
        "is_dangerous": True,
        "species": ["Entoloma sinuatum"],
        "commons_categories": ["Entoloma sinuatum"],
        "wild_europe_only": False,
    },
    {
        "slug": "omphalotus_olearius",
        "common_name": "Seta de olivo (tóxica)",
        "category": "toxic",
        "is_dangerous": True,
        "species": ["Omphalotus olearius"],
        "commons_categories": ["Omphalotus olearius"],
        "wild_europe_only": False,
    },
]

# Strict photo-level license verification regexes
_FORBIDDEN_LIC_RE = re.compile(
    r"(by[-_ ]?nc|non[- ]?commercial|by[-_ ]?nd|no[- ]?derivatives|all\s+rights\s+reserved|copyrighted|gfdl)",
    re.IGNORECASE,
)
_CC_BY_SA_RE = re.compile(r"(by[-_ ]?sa|share[- ]?alike)", re.IGNORECASE)
_CC0_PD_RE = re.compile(
    r"(creativecommons\.org/publicdomain/zero|\bcc0\b|\bpublic\s*domain\b|\bpd[-_](self|user|old|author)\b)",
    re.IGNORECASE,
)
_CC_BY_RE = re.compile(
    r"(creativecommons\.org/licenses/by/(?:1\.0|2\.0|2\.5|3\.0|4\.0)|\bcc[-_ ]?by(?:[-_ ]?(?:1\.0|2\.0|2\.5|3\.0|4\.0))?\b)",
    re.IGNORECASE,
)

CULTIVATED_PHOTO_RE = re.compile(
    r"("
    r"cultivad|cultivo|supermercad|market|grocery|store|bought|cooked|dish|plate|kitchen|recipe|"
    r"sliced|chopped|pan|grill|fry|soup|pasta|salad|package|packaging|tray|box|plastic|"
    r"grow\s*kit|substrate|indoor|farm|king\s*oyster\s*(?:mushroom\s*)?(?:cut|sliced|cooked|market|farm|box)"
    r")",
    re.IGNORECASE,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")


# --------------------------------------------------------------------------- pure verification & split helpers
def verify_photo_license(
    raw_license: Optional[str],
    license_url: Optional[str] = None,
    allow_cc_by_sa: bool = False,
) -> Tuple[bool, str]:
    """Photo-level license verifier.

    Returns (is_allowed, normalized_tag) where normalized_tag is one of:
      'CC0', 'CC_BY', 'CC_BY_SA', 'REJECTED_NC_OR_RESTRICTED', 'REJECTED_UNKNOWN'
    """
    combined = " ".join(x for x in (str(raw_license or ""), str(license_url or "")) if x).strip()
    if not combined:
        return False, "REJECTED_UNKNOWN"
    if _FORBIDDEN_LIC_RE.search(combined):
        return False, "REJECTED_NC_OR_RESTRICTED"
    if _CC_BY_SA_RE.search(combined):
        return (True, "CC_BY_SA") if allow_cc_by_sa else (False, "CC_BY_SA")
    if _CC0_PD_RE.search(combined):
        return True, "CC0"
    if _CC_BY_RE.search(combined):
        return True, "CC_BY"
    return False, "REJECTED_UNKNOWN"


def classify_gbif_source_platform(occ: Dict[str, Any], media_identifier: str = "") -> str:
    """Return 'inaturalist' if an occurrence/photo comes from iNaturalist, else 'gbif_other'."""
    dkey = str(occ.get("datasetKey") or "").strip().lower()
    if dkey in INAT_DATASET_KEYS:
        return "inaturalist"
    if "inaturalist" in str(media_identifier or "").lower():
        return "inaturalist"
    for field in ("datasetName", "publisher", "institutionCode", "references"):
        if "inaturalist" in str(occ.get(field) or "").lower():
            return "inaturalist"
    return "gbif_other"


def is_wild_european_cardo_photo(
    title_or_text: str,
    country_code: Optional[str] = None,
    continent: Optional[str] = None,
    basis_of_record: Optional[str] = None,
    establishment_means: Optional[str] = None,
) -> bool:
    """Filter out cultivated/grocery/cooked/non-European Pleurotus eryngii photos."""
    if country_code:
        if country_code.upper() not in WILD_EUROPE_COUNTRIES:
            return False
    if continent:
        if continent.upper() != "EUROPE":
            return False
    if basis_of_record:
        if basis_of_record.upper() != "HUMAN_OBSERVATION":
            return False
    if establishment_means:
        if establishment_means.upper() in ("MANAGED", "CULTIVATED", "INTRODUCED"):
            return False
    if title_or_text and CULTIVATED_PHOTO_RE.search(title_or_text):
        return False
    return True


def filter_records_by_inat_policy(
    records: Sequence[Dict[str, Any]],
    include_inat: bool = False,
) -> List[Dict[str, Any]]:
    """Filter photo records according to --no-inat / --include-inat toggle."""
    if include_inat:
        return list(records)
    return [r for r in records if str(r.get("source_platform") or "") != "inaturalist"]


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
    return bin(int(h1) ^ int(h2)).count("1")


def deduplicate_by_dhash(records: Sequence[Dict[str, Any]], max_hamming: int = 4) -> List[Dict[str, Any]]:
    """Drop near-duplicate photos per class using 64-bit perceptual dHash."""
    kept: List[Dict[str, Any]] = []
    seen_by_cls: Dict[str, List[int]] = defaultdict(list)
    for rec in records:
        cls_slug = str(rec.get("class_slug") or "")
        dh = rec.get("dhash")
        if dh is None:
            kept.append(rec)
            continue
        dh_i = int(dh)
        if any(hamming_distance(dh_i, prev) <= max_hamming for prev in seen_by_cls[cls_slug]):
            continue
        seen_by_cls[cls_slug].append(dh_i)
        kept.append(rec)
    return kept


def split_by_author(
    records: Sequence[Dict[str, Any]],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = SEED,
) -> Dict[str, List[Dict[str, Any]]]:
    """Deterministic author-grouped split: no author appears in more than one split."""
    if not (0.1 < train_ratio < 0.95 and 0.0 < val_ratio < 0.5 and train_ratio + val_ratio < 0.99):
        raise ValueError("Invalid split ratios")
    train_cut = int(round(train_ratio * 100))
    val_cut = int(round((train_ratio + val_ratio) * 100))
    parts: Dict[str, List[Dict[str, Any]]] = {"train": [], "val": [], "test": []}
    for rec in records:
        author = str(rec.get("author") or rec.get("observation_id") or rec.get("photo_id") or "").strip().lower()
        h = int(hashlib.sha256(f"{seed}|{author}".encode("utf-8")).hexdigest(), 16) % 100
        if h < train_cut:
            parts["train"].append(dict(rec))
        elif h < val_cut:
            parts["val"].append(dict(rec))
        else:
            parts["test"].append(dict(rec))
    return parts


def _strip_html(s: str) -> str:
    return HTML_TAG_RE.sub("", str(s or "")).strip()


# --------------------------------------------------------------------------- API clients
class OpenMediaClient:
    def __init__(self, timeout: int = 35):
        self.timeout = timeout
        self.sess = requests.Session()
        self.sess.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
        self.sess.mount("https://", adapter)
        self.sess.mount("http://", adapter)

    def get_json(self, url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        for attempt in range(5):
            try:
                r = self.sess.get(url, params=params, timeout=(15, self.timeout))
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(min(20.0, 1.5 * (2 ** attempt)))
                    continue
                return {}
            except Exception:
                time.sleep(min(15.0, 1.5 * (2 ** attempt)))
        return {}

    def get_bytes(self, url: str) -> Optional[bytes]:
        for attempt in range(4):
            try:
                r = self.sess.get(url, timeout=(15, self.timeout))
                if r.status_code == 200:
                    return r.content
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(min(20.0, 2.0 * (2 ** attempt)))
                    continue
                return None
            except Exception:
                time.sleep(min(15.0, 2.0 * (2 ** attempt)))
        return None


def audit_and_list_wikimedia(
    client: OpenMediaClient,
    cls_spec: Dict[str, Any],
    max_files_per_cat: int = 250,
    allow_cc_by_sa: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Query Wikimedia Commons category image metadata and apply photo-level license checks."""
    accepted: List[Dict[str, Any]] = []
    stats: Counter = Counter()
    seen_titles: Set[str] = set()

    for cat in cls_spec["commons_categories"]:
        cmcontinue: Optional[str] = None
        fetched_in_cat = 0
        while fetched_in_cat < max_files_per_cat:
            params: Dict[str, Any] = {
                "action": "query",
                "format": "json",
                "generator": "categorymembers",
                "gcmtitle": f"Category:{cat}",
                "gcmtype": "file",
                "gcmlimit": min(50, max_files_per_cat - fetched_in_cat),
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|size|mime",
                "iiurlwidth": 640,
            }
            if cmcontinue:
                params["gcmcontinue"] = cmcontinue
            data = client.get_json(COMMONS_API_URL, params=params)
            pages = (data.get("query") or {}).get("pages") or {}
            if not pages:
                break
            for page in pages.values():
                title = str(page.get("title") or "")
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                fetched_in_cat += 1
                ii_list = page.get("imageinfo") or []
                if not ii_list:
                    continue
                ii = ii_list[0]
                mime = str(ii.get("mime") or "").lower()
                if not (mime.startswith("image/jpeg") or mime.startswith("image/png") or mime.startswith("image/webp")):
                    stats["skipped_non_photo"] += 1
                    continue
                meta = ii.get("extmetadata") or {}
                lic_short = _strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
                lic_url = _strip_html((meta.get("LicenseUrl") or {}).get("value", ""))
                desc = _strip_html((meta.get("ImageDescription") or {}).get("value", ""))
                artist = _strip_html((meta.get("Artist") or {}).get("value", "")) or title

                stats["commons_total_inspected"] += 1
                ok_lic, norm_lic = verify_photo_license(lic_short, lic_url, allow_cc_by_sa=allow_cc_by_sa)
                if norm_lic == "CC_BY_SA":
                    stats["commons_cc_by_sa"] += 1
                if not ok_lic:
                    stats[f"rejected_{norm_lic.lower()}"] += 1
                    continue

                if cls_spec.get("wild_europe_only"):
                    if not is_wild_european_cardo_photo(f"{title} {desc}"):
                        stats["rejected_cultivated_or_indoor"] += 1
                        continue

                img_url = str(ii.get("thumburl") or ii.get("url") or "")
                if not img_url:
                    continue
                pid = hashlib.sha1(title.encode("utf-8")).hexdigest()[:16]
                stats[f"accepted_{norm_lic.lower()}"] += 1
                accepted.append(
                    {
                        "class_slug": cls_spec["slug"],
                        "is_dangerous": bool(cls_spec["is_dangerous"]),
                        "species": cat,
                        "source_platform": "wikimedia",
                        "observation_id": f"wm_{pid}",
                        "photo_id": f"wm_{pid}",
                        "author": artist[:120],
                        "license": norm_lic,
                        "license_raw": lic_short,
                        "license_url": lic_url,
                        "image_url": img_url,
                        "country_code": "",
                        "title": title,
                    }
                )
            cmcontinue = (data.get("continue") or {}).get("gcmcontinue")
            if not cmcontinue:
                break
            time.sleep(0.05)

    return accepted, dict(stats)


def audit_and_list_gbif_media(
    client: OpenMediaClient,
    cls_spec: Dict[str, Any],
    max_obs_per_species: int = 300,
    audit_only: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """Query GBIF CC0/CC-BY StillImage occurrences, cleanly separating non-iNat vs iNat photos."""
    non_inat_photos: List[Dict[str, Any]] = []
    inat_photos: List[Dict[str, Any]] = []
    gbif_stats: Dict[str, Any] = {
        "gbif_open_obs_universe_total": 0,
        "gbif_open_obs_universe_inat": 0,
        "gbif_open_obs_universe_non_inat": 0,
        "photos_rejected_nc_or_unknown": 0,
        "photos_rejected_cultivated": 0,
        "photos_verified_non_inat": 0,
        "photos_verified_inat": 0,
        "by_species": {},
    }

    per_sp_sample = 90 if audit_only else max_obs_per_species
    seen_urls: Set[str] = set()
    seen_taxon_keys: Set[int] = set()

    for sp in cls_spec["species"]:
        # Resolve canonical GBIF taxonKey so taxonomic synonyms (e.g. Clitocybe dealbata -> C. rivulosa)
        # are never double-counted in universe totals or photo samples.
        match = client.get_json(
            "https://api.gbif.org/v1/species/match",
            params={"name": sp, "kingdom": "Fungi", "strict": "true"},
        )
        tkey = match.get("speciesKey") or match.get("usageKey")
        if tkey:
            tkey_int = int(tkey)
            if tkey_int in seen_taxon_keys:
                gbif_stats["by_species"][sp] = {
                    "synonym_of_already_counted_taxon_key": tkey_int,
                    "canonical_name": match.get("canonicalName") or sp,
                }
                continue
            seen_taxon_keys.add(tkey_int)
            base_q: Dict[str, Any] = {
                "taxonKey": tkey_int,
                "mediaType": "StillImage",
                "basisOfRecord": "HUMAN_OBSERVATION",
                "continent": "EUROPE",
            }
        else:
            base_q = {
                "scientificName": sp,
                "mediaType": "StillImage",
                "basisOfRecord": "HUMAN_OBSERVATION",
                "continent": "EUROPE",
            }
        # Exact GBIF universe counts for CC0 + CC_BY_4_0 (total vs iNat)
        c_total = 0
        c_inat = 0
        for lic in ("CC0_1_0", "CC_BY_4_0"):
            d_all = client.get_json(GBIF_SEARCH_URL, params=dict(base_q, license=lic, limit=0))
            d_in = client.get_json(
                GBIF_SEARCH_URL,
                params=dict(base_q, license=lic, datasetKey="50c9509d-22c7-4a22-a47d-8c48425ef4a7", limit=0),
            )
            c_total += int(d_all.get("count") or 0)
            c_inat += int(d_in.get("count") or 0)
        c_non_inat = max(0, c_total - c_inat)
        gbif_stats["gbif_open_obs_universe_total"] += c_total
        gbif_stats["gbif_open_obs_universe_inat"] += c_inat
        gbif_stats["gbif_open_obs_universe_non_inat"] += c_non_inat
        sp_stat = {
            "taxon_key": int(tkey) if tkey else None,
            "obs_open_europe_total": c_total,
            "obs_open_europe_inat": c_inat,
            "obs_open_europe_non_inat": c_non_inat,
            "verified_photos_non_inat_sample": 0,
            "verified_photos_inat_sample": 0,
        }

        # Pull photo metadata cleanly for both iNat and non-iNat
        for lic in ("CC0_1_0", "CC_BY_4_0"):
            offset = 0
            while offset < per_sp_sample:
                q = dict(base_q, license=lic, limit=min(150, per_sp_sample - offset), offset=offset)
                payload = client.get_json(GBIF_SEARCH_URL, params=q)
                batch = payload.get("results") or []
                if not batch:
                    break
                for occ in batch:
                    cc = str(occ.get("countryCode") or "").upper()
                    remarks = " ".join(str(occ.get(k) or "") for k in ("locality", "occurrenceRemarks", "habitat"))
                    if cls_spec.get("wild_europe_only"):
                        if not is_wild_european_cardo_photo(
                            remarks,
                            country_code=cc or None,
                            continent=occ.get("continent"),
                            basis_of_record=occ.get("basisOfRecord"),
                            establishment_means=occ.get("establishmentMeans"),
                        ):
                            gbif_stats["photos_rejected_cultivated"] += 1
                            continue
                    obs_key = str(occ.get("key") or "")
                    for idx_m, m in enumerate((occ.get("media") or [])[:3]):
                        url = str(m.get("identifier") or "")
                        if not url or url in seen_urls:
                            continue
                        seen_urls.add(url)
                        # Photo-level license check (never trust record-level alone!)
                        ok_lic, norm_lic = verify_photo_license(m.get("license"), allow_cc_by_sa=False)
                        if not ok_lic:
                            gbif_stats["photos_rejected_nc_or_unknown"] += 1
                            continue
                        platform = classify_gbif_source_platform(occ, url)
                        author = str(m.get("rightsHolder") or m.get("creator") or occ.get("recordedBy") or obs_key).strip()
                        pid = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
                        # For iNat S3 URLs, prefer medium resolution to save bandwidth
                        dl_url = url.replace("/original.", "/medium.") if "inaturalist-open-data" in url else url
                        rec = {
                            "class_slug": cls_spec["slug"],
                            "is_dangerous": bool(cls_spec["is_dangerous"]),
                            "species": sp,
                            "source_platform": platform,
                            "observation_id": f"gbif_{obs_key}",
                            "photo_id": f"{platform}_{pid}_{idx_m}",
                            "author": author[:120],
                            "license": norm_lic,
                            "license_raw": str(m.get("license") or ""),
                            "license_url": str(m.get("license") or ""),
                            "image_url": dl_url,
                            "country_code": cc,
                            "dataset_key": str(occ.get("datasetKey") or ""),
                        }
                        if platform == "inaturalist":
                            inat_photos.append(rec)
                            gbif_stats["photos_verified_inat"] += 1
                            sp_stat["verified_photos_inat_sample"] += 1
                        else:
                            non_inat_photos.append(rec)
                            gbif_stats["photos_verified_non_inat"] += 1
                            sp_stat["verified_photos_non_inat_sample"] += 1
                offset += len(batch)
                if payload.get("endOfRecords") or len(batch) < 150:
                    break
                time.sleep(0.05)
        gbif_stats["by_species"][sp] = sp_stat

    return non_inat_photos, inat_photos, gbif_stats


def write_credits_csv(path: Path, records: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["photo_id", "class_slug", "species", "source_platform", "author", "license", "license_url", "image_url"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow(r)


def download_selected_photos(
    client: OpenMediaClient,
    records: Sequence[Dict[str, Any]],
    out_dir: Path,
    min_side: int = 224,
    sleep_s: float = 0.15,
) -> List[Dict[str, Any]]:
    """Download, verify min resolution, compute 64-bit dHash, and deduplicate."""
    img_root = out_dir / "images"
    img_root.mkdir(parents=True, exist_ok=True)
    saved: List[Dict[str, Any]] = []
    for rec in records:
        cls_dir = img_root / rec["class_slug"]
        cls_dir.mkdir(parents=True, exist_ok=True)
        out_path = cls_dir / f"{rec['photo_id']}.jpg"
        if out_path.exists() and out_path.stat().st_size > 1000:
            try:
                with Image.open(out_path) as im:
                    pil = im.convert("RGB")
                if min(pil.width, pil.height) >= min_side:
                    r2 = dict(rec, path=str(out_path.relative_to(out_dir)), width=pil.width, height=pil.height, dhash=compute_dhash(pil))
                    saved.append(r2)
                    continue
            except Exception:
                pass
        raw_bytes = client.get_bytes(rec["image_url"])
        if not raw_bytes:
            continue
        try:
            pil = Image.open(BytesIO(raw_bytes)).convert("RGB")
        except Exception:
            continue
        if min(pil.width, pil.height) < min_side:
            continue
        tmp = out_path.with_suffix(".tmp")
        pil.save(tmp, format="JPEG", quality=92)
        tmp.replace(out_path)
        saved.append(dict(rec, path=str(out_path.relative_to(out_dir)), width=pil.width, height=pil.height, dhash=compute_dhash(pil)))
        if sleep_s > 0:
            time.sleep(sleep_s)
    return deduplicate_by_dhash(saved, max_hamming=4)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    grp = parser.add_mutually_exclusive_group()
    grp.add_argument("--no-inat", dest="include_inat", action="store_false", help="Exclude iNaturalist photos (default; Wikimedia + non-iNat GBIF only).")
    grp.add_argument("--include-inat", dest="include_inat", action="store_true", help="Include iNaturalist CC0/CC-BY photos (tagged separately in manifest & credits).")
    parser.set_defaults(include_inat=False)
    parser.add_argument("--audit-only", action="store_true", help="Lightweight API availability audit only (no JPEG download). Writes data/validation/vision_niscalo_cardo_audit.json.")
    parser.add_argument("--allow-cc-by-sa", action="store_true", help="Optionally accept Wikimedia CC BY-SA (disabled by default for strict non-copyleft compliance).")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-per-class", type=int, default=350)
    parser.add_argument("--min-side", type=int, default=224)
    parser.add_argument("--sleep", type=float, default=0.15)
    args = parser.parse_args()

    client = OpenMediaClient()
    audit_report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "audit_only" if args.audit_only else ("include_inat" if args.include_inat else "no_inat"),
        "license_policy": {
            "strict_allowed": ["CC0", "CC_BY"] + (["CC_BY_SA"] if args.allow_cc_by_sa else []),
            "rejected": ["CC_BY_NC", "CC_BY_ND", "All Rights Reserved", "Unknown"] + ([] if args.allow_cc_by_sa else ["CC_BY_SA (tracked separately)"]),
            "inaturalist_policy": "Cleanly segregated via `source_platform: 'inaturalist'` and separate `creditos_inat.csv` pending final decision.",
        },
        "classes": {},
        "totals": {},
    }

    all_non_inat: List[Dict[str, Any]] = []
    all_inat: List[Dict[str, Any]] = []

    for cls_spec in VISION_CLASSES:
        slug = cls_spec["slug"]
        print(f"[VISION AUDIT] {slug:20s} ({'DANGER' if cls_spec['is_dangerous'] else 'EDIBLE'}) ...", flush=True)
        wm_photos, wm_stats = audit_and_list_wikimedia(
            client,
            cls_spec,
            max_files_per_cat=150 if args.audit_only else args.max_per_class,
            allow_cc_by_sa=args.allow_cc_by_sa,
        )
        gbif_non_inat, gbif_inat, gbif_stats = audit_and_list_gbif_media(
            client,
            cls_spec,
            max_obs_per_species=args.max_per_class,
            audit_only=args.audit_only,
        )

        non_inat_cls = wm_photos + gbif_non_inat
        all_non_inat.extend(non_inat_cls[: args.max_per_class])
        all_inat.extend(gbif_inat[: args.max_per_class])

        audit_report["classes"][slug] = {
            "common_name": cls_spec["common_name"],
            "category": cls_spec["category"],
            "is_dangerous": bool(cls_spec["is_dangerous"]),
            "species": cls_spec["species"],
            "wild_europe_only": bool(cls_spec.get("wild_europe_only")),
            "wikimedia_strict_cc0_ccby": len(wm_photos),
            "wikimedia_cc_by_sa_additional": int(wm_stats.get("commons_cc_by_sa", 0)),
            "wikimedia_stats": wm_stats,
            "gbif_non_inat_obs_open_europe": int(gbif_stats["gbif_open_obs_universe_non_inat"]),
            "gbif_inat_obs_open_europe": int(gbif_stats["gbif_open_obs_universe_inat"]),
            "gbif_verified_photos_non_inat_sample": len(gbif_non_inat),
            "gbif_verified_photos_inat_sample": len(gbif_inat),
            "gbif_photos_rejected_nc_or_unknown": int(gbif_stats["photos_rejected_nc_or_unknown"]),
            "gbif_photos_rejected_cultivated": int(gbif_stats["photos_rejected_cultivated"]),
            "available_non_inat_verified_sample": len(non_inat_cls),
            "available_with_inat_verified_sample": len(non_inat_cls) + len(gbif_inat),
            "by_species": gbif_stats["by_species"],
        }
        c_row = audit_report["classes"][slug]
        print(
            f"  -> Wikimedia CC0/CC-BY={c_row['wikimedia_strict_cc0_ccby']} (+CC-BY-SA={c_row['wikimedia_cc_by_sa_additional']}) | "
            f"GBIF EU open obs: non-iNat={c_row['gbif_non_inat_obs_open_europe']}, iNat={c_row['gbif_inat_obs_open_europe']} | "
            f"verified sample: non-iNat={c_row['available_non_inat_verified_sample']}, +iNat={c_row['available_with_inat_verified_sample']}",
            flush=True,
        )

    audit_report["totals"] = {
        "wikimedia_strict_cc0_ccby": sum(v["wikimedia_strict_cc0_ccby"] for v in audit_report["classes"].values()),
        "wikimedia_cc_by_sa_additional": sum(v["wikimedia_cc_by_sa_additional"] for v in audit_report["classes"].values()),
        "gbif_non_inat_obs_open_europe": sum(v["gbif_non_inat_obs_open_europe"] for v in audit_report["classes"].values()),
        "gbif_inat_obs_open_europe": sum(v["gbif_inat_obs_open_europe"] for v in audit_report["classes"].values()),
        "verified_sample_non_inat": sum(v["available_non_inat_verified_sample"] for v in audit_report["classes"].values()),
        "verified_sample_with_inat": sum(v["available_with_inat_verified_sample"] for v in audit_report["classes"].values()),
    }

    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(audit_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved Vision open-license audit -> {AUDIT_OUT}")

    if args.audit_only:
        return

    selected = filter_records_by_inat_policy(all_non_inat + all_inat, include_inat=args.include_inat)
    downloaded = download_selected_photos(client, selected, args.out_dir, min_side=args.min_side, sleep_s=args.sleep)
    splits = split_by_author(downloaded)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    non_inat_dl = [r for r in downloaded if r["source_platform"] != "inaturalist"]
    inat_dl = [r for r in downloaded if r["source_platform"] == "inaturalist"]
    write_credits_csv(args.out_dir / "creditos_non_inat.csv", non_inat_dl)
    write_credits_csv(args.out_dir / "creditos_inat.csv", inat_dl)
    write_credits_csv(args.out_dir / "creditos_all.csv", downloaded)

    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "include_inat": bool(args.include_inat),
        "classes": VISION_CLASSES,
        "counts": {
            "total": len(downloaded),
            "non_inat": len(non_inat_dl),
            "inat": len(inat_dl),
            "splits": {k: len(v) for k, v in splits.items()},
        },
        "splits": splits,
    }
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved manifest ({len(downloaded)} photos) -> {args.out_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()

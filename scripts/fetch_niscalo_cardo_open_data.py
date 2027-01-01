#!/usr/bin/env python3
"""Collect license-segregated GBIF occurrence data for Níscalo, Seta de cardo & Eryngium campestre.

Produces strictly separated commercial-safe (CC0 / CC BY 4.0) and evaluation-only (all licenses,
including CC BY-NC such as Anthos/Observation.org) datasets, plus CC BY attribution credits and
an audit summary across Spain, SW Europe, and Boletaria's 8 active zones.

Usage:
    PYTHONPATH=src python3 scripts/fetch_niscalo_cardo_open_data.py
    PYTHONPATH=src python3 scripts/fetch_niscalo_cardo_open_data.py --max-per-query 1500
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import requests
from requests.adapters import HTTPAdapter
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
VALIDATION_DIR = ROOT / "data" / "validation"
ZONES_YAML = ROOT / "config" / "madrid_zones.yaml"

GBIF_MATCH_URL = "https://api.gbif.org/v1/species/match"
GBIF_SEARCH_URL = "https://api.gbif.org/v1/occurrence/search"
GBIF_DATASET_URL = "https://api.gbif.org/v1/dataset"
USER_AGENT = "BoletariaOpenDataCollector/1.0 (+https://boletaria.es)"

# Canonical iNaturalist Research-Grade GBIF datasetKey + known alias UUIDs
INAT_DATASET_KEYS: Set[str] = {
    "50c9509d-22c7-4a22-a47d-8c48425ef4a7",
    "50c9509d-22c1-447f-beba-402ec67b7f5f",
}
PLANTNET_DATASET_KEYS: Set[str] = {
    "7a3679ef-5582-4aaa-81f0-8c2545cafc81",
}
ANTHOS_DATASET_KEYS: Set[str] = {
    "4cf3eec1-b902-40c9-b15b-05c5fe5928b6",
}

OPEN_COMMERCIAL_LICENSES: Set[str] = {"CC0_1_0", "CC_BY_4_0"}
WILD_EUROPE_COUNTRIES: Tuple[str, ...] = ("ES", "PT", "FR", "IT", "GR")
SW_EUROPE_COUNTRIES: Tuple[str, ...] = ("ES", "PT", "FR", "IT")

# Central Spain box encompassing all 8 active zones + surrounding mountain buffers
CENTRAL_SPAIN_BBOX: Dict[str, float] = {
    "min_lat": 40.0,
    "max_lat": 42.3,
    "min_lon": -5.2,
    "max_lon": -2.3,
}

TARGET_SPECIES: List[Dict[str, Any]] = [
    # Níscalo (Lactarius sect. Deliciosi)
    {"group": "niscalo", "name": "Lactarius deliciosus", "kingdom": "Fungi", "countries": SW_EUROPE_COUNTRIES},
    {"group": "niscalo", "name": "Lactarius sanguifluus", "kingdom": "Fungi", "countries": SW_EUROPE_COUNTRIES},
    {"group": "niscalo", "name": "Lactarius vinosus", "kingdom": "Fungi", "countries": SW_EUROPE_COUNTRIES},
    {"group": "niscalo", "name": "Lactarius quieticolor", "kingdom": "Fungi", "countries": SW_EUROPE_COUNTRIES},
    {"group": "niscalo", "name": "Lactarius semisanguifluus", "kingdom": "Fungi", "countries": SW_EUROPE_COUNTRIES},
    # Seta de cardo (Pleurotus eryngii) — strict wild European filter
    {"group": "cardo", "name": "Pleurotus eryngii", "kingdom": "Fungi", "countries": WILD_EUROPE_COUNTRIES},
    # Host plant proxy for Seta de cardo
    {"group": "host_cardo", "name": "Eryngium campestre", "kingdom": "Plantae", "countries": ("ES",)},
]

CULTIVATED_KEYWORDS_RE = re.compile(
    r"\b("
    r"cultivad[oa]s?|cultivo|supermercado|tienda|fruter[ií]a|comprad[oa]|"
    r"grow\s*kit|mushroom\s*kit|indoor|store[- ]?bought|grocery|supermarket|"
    r"cultivated|farmed|commercial\s+substrate|sawdust\s+block|plastic\s+bag"
    r")\b",
    re.IGNORECASE,
)

DISALLOWED_ESTABLISHMENT: Set[str] = {"MANAGED", "CULTIVATED", "INTRODUCED"}


# --------------------------------------------------------------------------- pure classification helpers
def normalize_license(raw: Optional[str]) -> str:
    """Normalize a GBIF license enum or Creative Commons URL into a canonical token."""
    if not raw:
        return "UNKNOWN"
    s = str(raw).strip()
    su = s.upper()
    if su in ("CC0_1_0", "CC_BY_4_0", "CC_BY_NC_4_0", "CC_BY_SA_4_0", "CC_BY_NC_SA_4_0"):
        return su
    sl = s.lower()
    if "publicdomain/zero" in sl or re.search(r"\bcc0\b", sl):
        return "CC0_1_0"
    if "by-nc-nd" in sl or "by_nc_nd" in sl:
        return "CC_BY_NC_ND_4_0"
    if "by-nc-sa" in sl or "by_nc_sa" in sl:
        return "CC_BY_NC_SA_4_0"
    if "by-nc" in sl or "by_nc" in sl:
        return "CC_BY_NC_4_0"
    if "by-nd" in sl or "by_nd" in sl:
        return "CC_BY_ND_4_0"
    if "by-sa" in sl or "by_sa" in sl:
        return "CC_BY_SA_4_0"
    if "licenses/by/" in sl or re.search(r"\bcc[-_ ]?by\b", sl):
        return "CC_BY_4_0"
    return su.replace("-", "_").replace(" ", "_")


def is_open_commercial_license(raw: Optional[str]) -> bool:
    """Return True strictly for CC0 or CC BY (rejects NC, ND, SA, Unknown, All Rights Reserved)."""
    return normalize_license(raw) in OPEN_COMMERCIAL_LICENSES


def is_inaturalist_record(rec: Dict[str, Any]) -> bool:
    """Detect whether a GBIF occurrence originates from iNaturalist."""
    dkey = str(rec.get("datasetKey") or rec.get("dataset_key") or "").strip().lower()
    if dkey in INAT_DATASET_KEYS:
        return True
    for field in ("datasetName", "dataset_name", "publisher", "institutionCode", "collectionCode", "references"):
        val = str(rec.get(field) or "").lower()
        if "inaturalist" in val:
            return True
    for m in rec.get("media") or []:
        if "inaturalist" in str(m.get("identifier") or "").lower():
            return True
    return False


def is_plantnet_record(rec: Dict[str, Any]) -> bool:
    dkey = str(rec.get("datasetKey") or rec.get("dataset_key") or "").strip().lower()
    if dkey in PLANTNET_DATASET_KEYS:
        return True
    for field in ("datasetName", "dataset_name", "publisher", "institutionCode"):
        val = str(rec.get(field) or "").lower()
        if "plantnet" in val or "pl@ntnet" in val:
            return True
    return False


def is_anthos_record(rec: Dict[str, Any]) -> bool:
    dkey = str(rec.get("datasetKey") or rec.get("dataset_key") or "").strip().lower()
    if dkey in ANTHOS_DATASET_KEYS:
        return True
    for field in ("datasetName", "dataset_name", "publisher"):
        if "anthos" in str(rec.get(field) or "").lower():
            return True
    return False


def classify_season(month: Optional[int]) -> str:
    """Map month 1..12 into 'spring' (Mar-May), 'autumn' (Sep-Dec), or 'other'."""
    if month is None:
        return "other"
    m = int(month)
    if m in (3, 4, 5):
        return "spring"
    if m in (9, 10, 11, 12):
        return "autumn"
    return "other"


def load_zone_bboxes(yaml_path: Path = ZONES_YAML) -> Dict[str, Dict[str, float]]:
    """Load all 8 active Boletaria zone bounding boxes from config/madrid_zones.yaml."""
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    zones = raw.get("zones") or {}
    out: Dict[str, Dict[str, float]] = {}
    for zid, zcfg in zones.items():
        if zcfg.get("hidden"):
            continue
        bb = zcfg["bbox_wgs84"]
        out[str(zid)] = {
            "min_lon": float(bb["min_lon"]),
            "max_lon": float(bb["max_lon"]),
            "min_lat": float(bb["min_lat"]),
            "max_lat": float(bb["max_lat"]),
        }
    return out


def assign_zone_id(lon: float, lat: float, zone_bboxes: Dict[str, Dict[str, float]]) -> Optional[str]:
    """Return the first matching Boletaria zone_id for (lon, lat), or None."""
    for zid, b in zone_bboxes.items():
        if b["min_lon"] <= lon <= b["max_lon"] and b["min_lat"] <= lat <= b["max_lat"]:
            return zid
    return None


def is_wild_european_cardo(rec: Dict[str, Any]) -> bool:
    """Reject cultivated/store-bought/non-European Pleurotus eryngii observations."""
    country = str(rec.get("countryCode") or rec.get("country_code") or "").upper()
    if country and country not in WILD_EUROPE_COUNTRIES:
        return False
    continent = str(rec.get("continent") or "").upper()
    if continent and continent != "EUROPE":
        return False
    basis = str(rec.get("basisOfRecord") or rec.get("basis_of_record") or "").upper()
    if basis and basis != "HUMAN_OBSERVATION":
        return False
    est = str(rec.get("establishmentMeans") or "").upper()
    if est in DISALLOWED_ESTABLISHMENT:
        return False
    text_blob = " ".join(
        str(rec.get(k) or "")
        for k in ("locality", "occurrenceRemarks", "habitat", "eventRemarks", "verbatimLocality")
    )
    if text_blob and CULTIVATED_KEYWORDS_RE.search(text_blob):
        return False
    return True


def parse_event_date(rec: Dict[str, Any]) -> Tuple[Optional[str], Optional[int], Optional[int], bool]:
    """Extract (event_date, year, month, has_exact_day) rejecting ambiguous multi-day spans."""
    raw_ev = str(rec.get("eventDate") or "").strip()
    parts = [p[:10] for p in raw_ev.split("/") if p.strip()]
    unique_days = set(parts)
    year = rec.get("year")
    month = rec.get("month")
    day = rec.get("day")

    exact_iso: Optional[str] = None
    has_exact_day = False
    if len(unique_days) == 1:
        cand = next(iter(unique_days))
        if len(cand) == 10 and cand[4] == "-" and cand[7] == "-" and day is not None:
            exact_iso = cand
            has_exact_day = True
            if year is None:
                try:
                    year = int(cand[:4])
                except ValueError:
                    pass
            if month is None:
                try:
                    month = int(cand[5:7])
                except ValueError:
                    pass
    if exact_iso is None and year is not None and month is not None:
        exact_iso = f"{int(year):04d}-{int(month):02d}"
    return (
        exact_iso,
        int(year) if year is not None else None,
        int(month) if month is not None else None,
        has_exact_day,
    )


def normalize_gbif_occurrence(
    raw: Dict[str, Any],
    group: str,
    canonical_name: str,
    taxon_key: int,
    zone_bboxes: Dict[str, Dict[str, float]],
    max_uncertainty_m: float = 15000.0,
) -> Optional[Dict[str, Any]]:
    """Clean, validate, and tag a single GBIF occurrence record."""
    lat = raw.get("decimalLatitude")
    lon = raw.get("decimalLongitude")
    if lat is None or lon is None:
        return None
    lat_f, lon_f = float(lat), float(lon)
    if not (34.0 <= lat_f <= 52.0 and -11.0 <= lon_f <= 29.0):
        return None

    unc = raw.get("coordinateUncertaintyInMeters")
    unc_f = float(unc) if unc is not None else None
    if unc_f is not None and unc_f > max_uncertainty_m:
        return None

    ev_date, year, month, has_exact_day = parse_event_date(raw)
    if year is None or not (2010 <= year <= 2026):
        return None
    # Fungi phenology requires exact day; perennial host plant accepts month-level spatial pins too
    if group != "host_cardo" and not has_exact_day:
        return None

    if group == "cardo" and not is_wild_european_cardo(raw):
        return None

    raw_lic = raw.get("license")
    norm_lic = normalize_license(raw_lic)
    is_open = is_open_commercial_license(norm_lic)
    is_inat = is_inaturalist_record(raw)
    zid = assign_zone_id(lon_f, lat_f, zone_bboxes)

    return {
        "gbif_id": raw.get("key"),
        "group": group,
        "scientific_name": canonical_name,
        "reported_species": raw.get("species") or canonical_name,
        "taxon_key": int(taxon_key),
        "country_code": str(raw.get("countryCode") or "").upper(),
        "state_province": str(raw.get("stateProvince") or "").strip() or None,
        "locality": str(raw.get("locality") or raw.get("municipality") or "").strip() or None,
        "lat": round(lat_f, 6),
        "lon": round(lon_f, 6),
        "uncertainty_m": round(unc_f, 1) if unc_f is not None else None,
        "spatial_250m": bool(unc_f is not None and unc_f <= 250.0),
        "event_date": ev_date,
        "year": year,
        "month": month,
        "has_exact_day": has_exact_day,
        "season": classify_season(month),
        "zone_id": zid,
        "basis_of_record": str(raw.get("basisOfRecord") or ""),
        "license": norm_lic,
        "license_raw": str(raw_lic or ""),
        "is_open_commercial": is_open,
        "is_inaturalist": is_inat,
        "is_plantnet": is_plantnet_record(raw),
        "is_anthos": is_anthos_record(raw),
        "dataset_key": str(raw.get("datasetKey") or ""),
        "dataset_name": str(raw.get("datasetName") or raw.get("institutionCode") or ""),
        "publisher": str(raw.get("publisher") or raw.get("publishingOrgKey") or ""),
        "recorded_by": str(raw.get("recordedBy") or "").strip() or None,
    }


def deduplicate_records(records: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate occurrences preferring open-commercial and higher spatial precision."""
    best: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
    for rec in records:
        key = (
            rec["group"],
            rec["scientific_name"],
            rec["event_date"] or f"{rec['year']}-{rec['month']}",
            round(float(rec["lat"]), 4),
            round(float(rec["lon"]), 4),
        )
        prev = best.get(key)
        if prev is None:
            best[key] = rec
            continue
        # Prefer open commercial, then non-iNat open, then smaller uncertainty
        def _rank(r: Dict[str, Any]) -> Tuple[int, int, float]:
            u = float(r["uncertainty_m"]) if r.get("uncertainty_m") is not None else 999999.0
            return (
                1 if r.get("is_open_commercial") else 0,
                0 if r.get("is_inaturalist") else 1,
                -u,
            )

        if _rank(rec) > _rank(prev):
            best[key] = rec
    out = list(best.values())
    out.sort(key=lambda r: (r["group"], r["scientific_name"], r["country_code"], r["event_date"] or "", r["lat"], r["lon"]))
    return out


# --------------------------------------------------------------------------- HTTP & GBIF API helpers
class GBIFClient:
    def __init__(self, timeout: int = 40):
        self.timeout = timeout
        self.sess = requests.Session()
        self.sess.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
        self.sess.mount("https://", adapter)
        self.sess.mount("http://", adapter)

    def get_json(self, url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        last_exc: Optional[Exception] = None
        for attempt in range(5):
            try:
                resp = self.sess.get(url, params=params, timeout=(15, self.timeout))
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code in (429, 500, 502, 503, 504):
                    time.sleep(min(20.0, 1.5 * (2 ** attempt)))
                    continue
                resp.raise_for_status()
            except Exception as exc:
                last_exc = exc
                time.sleep(min(15.0, 1.5 * (2 ** attempt)))
        raise RuntimeError(f"GBIF request failed ({url}): {last_exc}")

    def resolve_species(self, name: str, kingdom: str) -> Dict[str, Any]:
        data = self.get_json(GBIF_MATCH_URL, params={"name": name, "kingdom": kingdom, "strict": "true"})
        usage_key = data.get("usageKey") or data.get("speciesKey")
        if not usage_key:
            data = self.get_json(GBIF_MATCH_URL, params={"name": name, "kingdom": kingdom, "strict": "false"})
            usage_key = data.get("usageKey") or data.get("speciesKey")
        return {
            "query_name": name,
            "kingdom": kingdom,
            "match_type": data.get("matchType"),
            "status": data.get("status"),
            "usage_key": int(usage_key) if usage_key else None,
            "species_key": int(data["speciesKey"]) if data.get("speciesKey") else None,
            "canonical_name": data.get("canonicalName") or data.get("species") or name,
            "scientific_name": data.get("scientificName") or name,
        }

    def count_occurrences(self, params: Dict[str, Any]) -> int:
        q = dict(params)
        q["limit"] = 0
        data = self.get_json(GBIF_SEARCH_URL, params=q)
        return int(data.get("count") or 0)

    def fetch_occurrences(
        self,
        params: Dict[str, Any],
        max_records: int = 3000,
        sleep_s: float = 0.08,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        offset = 0
        limit = 300
        while offset < max_records:
            q = dict(params)
            q["limit"] = min(limit, max_records - offset)
            q["offset"] = offset
            data = self.get_json(GBIF_SEARCH_URL, params=q)
            batch = data.get("results") or []
            if not batch:
                break
            results.extend(batch)
            offset += len(batch)
            if data.get("endOfRecords") or len(batch) < limit:
                break
            if sleep_s > 0:
                time.sleep(sleep_s)
        return results

    def dataset_metadata(self, dataset_key: str) -> Dict[str, Any]:
        if not dataset_key:
            return {}
        try:
            d = self.get_json(f"{GBIF_DATASET_URL}/{dataset_key}")
            return {
                "dataset_key": dataset_key,
                "title": d.get("title") or "",
                "license": normalize_license(d.get("license")),
                "doi": d.get("doi") or "",
                "url": f"https://www.gbif.org/dataset/{dataset_key}",
                "publishing_organization_key": d.get("publishingOrganizationKey") or "",
            }
        except Exception:
            return {
                "dataset_key": dataset_key,
                "title": "",
                "license": "UNKNOWN",
                "doi": "",
                "url": f"https://www.gbif.org/dataset/{dataset_key}",
                "publishing_organization_key": "",
            }


def build_audit_summary(
    resolved_taxa: List[Dict[str, Any]],
    universe_counts: Dict[str, Any],
    all_records: Sequence[Dict[str, Any]],
    open_records: Sequence[Dict[str, Any]],
    zone_ids: Sequence[str],
) -> Dict[str, Any]:
    """Compute structured dataset audit summary for data/validation/niscalo_cardo_dataset_audit.json."""

    def _summarize_subset(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        by_group = Counter(r["group"] for r in rows)
        by_species = Counter(r["scientific_name"] for r in rows)
        by_country = Counter(r["country_code"] for r in rows)
        by_license = Counter(r["license"] for r in rows)
        by_season: Dict[str, Dict[str, int]] = defaultdict(lambda: Counter())
        by_zone: Dict[str, Dict[str, int]] = {zid: Counter() for zid in zone_ids}
        spatial_250m = Counter()
        inat_split: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "non_inat": 0, "inat": 0, "plantnet": 0, "anthos": 0})

        for r in rows:
            g = r["group"]
            by_season[g][r["season"]] += 1
            if r.get("zone_id") in by_zone:
                by_zone[r["zone_id"]][g] += 1
            if r.get("spatial_250m"):
                spatial_250m[g] += 1
            s = inat_split[g]
            s["total"] += 1
            if r.get("is_inaturalist"):
                s["inat"] += 1
            else:
                s["non_inat"] += 1
            if r.get("is_plantnet"):
                s["plantnet"] += 1
            if r.get("is_anthos"):
                s["anthos"] += 1

        return {
            "total": len(rows),
            "by_group": dict(sorted(by_group.items())),
            "by_species": dict(sorted(by_species.items())),
            "by_country": dict(sorted(by_country.items())),
            "by_license": dict(sorted(by_license.items())),
            "by_group_season": {g: dict(sorted(c.items())) for g, c in sorted(by_season.items())},
            "by_zone_id": {z: dict(sorted(c.items())) for z, c in by_zone.items()},
            "in_active_zones_total": {
                g: sum(by_zone[z].get(g, 0) for z in zone_ids)
                for g in ("niscalo", "cardo", "host_cardo")
            },
            "spatial_250m_by_group": dict(sorted(spatial_250m.items())),
            "source_split_by_group": {g: dict(v) for g, v in sorted(inat_split.items())},
        }

    # Check Spain-only breakdowns as well
    all_es = [r for r in all_records if r["country_code"] == "ES"]
    open_es = [r for r in open_records if r["country_code"] == "ES"]

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license_policy": {
            "open_commercial_allowed": sorted(OPEN_COMMERCIAL_LICENSES),
            "eval_all_notice": "Includes CC BY-NC (e.g. Anthos, Observation.org, NC iNaturalist) strictly for internal evaluation.",
            "inaturalist_flag_note": "All iNaturalist records are explicitly tagged `is_inaturalist: true` to allow instant inclusion/exclusion pending commercial AI policy decision.",
        },
        "resolved_taxa": resolved_taxa,
        "gbif_universe_counts_2010_2026": universe_counts,
        "collected_open_commercial": _summarize_subset(open_records),
        "collected_open_commercial_spain_only": _summarize_subset(open_es),
        "collected_eval_all": _summarize_subset(all_records),
        "collected_eval_all_spain_only": _summarize_subset(all_es),
    }


def write_csv(path: Path, rows: Sequence[Dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-per-query", type=int, default=2400, help="Max GBIF rows fetched per query slice.")
    parser.add_argument("--max-host-es", type=int, default=3000, help="Max Spain-wide open Eryngium campestre rows.")
    parser.add_argument("--sleep", type=float, default=0.05, help="Delay between paginated GBIF calls (s).")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    zone_bboxes = load_zone_bboxes(ZONES_YAML)
    client = GBIFClient()

    # 1. Dynamically resolve all target taxa via GBIF /v1/species/match
    resolved_taxa: List[Dict[str, Any]] = []
    seen_species_keys: Dict[Tuple[str, int], Dict[str, Any]] = {}
    for spec in TARGET_SPECIES:
        info = client.resolve_species(spec["name"], spec["kingdom"])
        info["group"] = spec["group"]
        info["countries"] = list(spec["countries"])
        resolved_taxa.append(info)
        tkey = info.get("species_key") or info.get("usage_key")
        print(
            f"[MATCH] {spec['group']:10s} | {spec['name']:26s} -> "
            f"usageKey={info['usage_key']} speciesKey={info['species_key']} "
            f"status={info['status']} canonical={info['canonical_name']}",
            flush=True,
        )
        if tkey and (spec["group"], tkey) not in seen_species_keys:
            seen_species_keys[(spec["group"], tkey)] = info

    # 2. Query exact GBIF universe counts (fast limit=0 queries) + fetch records
    universe_counts: Dict[str, Any] = {}
    raw_cleaned: List[Dict[str, Any]] = []

    for (group, tkey), info in seen_species_keys.items():
        cname = info["canonical_name"]
        countries = info["countries"]
        base_common: Dict[str, Any] = {
            "taxonKey": tkey,
            "hasCoordinate": "true",
            "hasGeospatialIssue": "false",
            "year": "2010,2026",
        }
        if group == "cardo":
            base_common["basisOfRecord"] = "HUMAN_OBSERVATION"
            base_common["continent"] = "EUROPE"

        # Exact universe counts per country (all vs CC0+CC_BY)
        u_entry: Dict[str, Any] = {"taxon_key": tkey, "group": group, "by_country": {}}
        for cc in countries:
            q_cc = dict(base_common, country=cc)
            c_all = client.count_occurrences(q_cc)
            c_cc0 = client.count_occurrences(dict(q_cc, license="CC0_1_0"))
            c_ccby = client.count_occurrences(dict(q_cc, license="CC_BY_4_0"))
            u_entry["by_country"][cc] = {
                "all": c_all,
                "open_cc0_ccby": c_cc0 + c_ccby,
                "cc0": c_cc0,
                "cc_by": c_ccby,
            }
        # Central Spain / 8-zone box universe count
        q_cen = dict(
            base_common,
            country="ES",
            decimalLatitude=f"{CENTRAL_SPAIN_BBOX['min_lat']},{CENTRAL_SPAIN_BBOX['max_lat']}",
            decimalLongitude=f"{CENTRAL_SPAIN_BBOX['min_lon']},{CENTRAL_SPAIN_BBOX['max_lon']}",
        )
        u_entry["central_spain_bbox"] = {
            "all": client.count_occurrences(q_cen),
            "open_cc0_ccby": (
                client.count_occurrences(dict(q_cen, license="CC0_1_0"))
                + client.count_occurrences(dict(q_cen, license="CC_BY_4_0"))
            ),
        }
        universe_counts[cname] = u_entry
        print(
            f"[COUNT] {cname:26s} | ES all={u_entry['by_country']['ES']['all']} "
            f"open={u_entry['by_country']['ES']['open_cc0_ccby']} | "
            f"CentralBox all={u_entry['central_spain_bbox']['all']} "
            f"open={u_entry['central_spain_bbox']['open_cc0_ccby']}",
            flush=True,
        )

        # Fetch strategy:
        # (A) Complete Central Spain bbox pass (all licenses + explicit open pass so NC never crowds out open)
        queries: List[Tuple[str, Dict[str, Any], int]] = [
            (f"{cname} [Central ES CC0]", dict(q_cen, license="CC0_1_0"), args.max_per_query),
            (f"{cname} [Central ES CC-BY]", dict(q_cen, license="CC_BY_4_0"), args.max_per_query),
            (f"{cname} [Central ES ALL]", q_cen, args.max_per_query),
        ]

        if group == "host_cardo":
            # Spain-wide open Eryngium campestre (Pl@ntNet CC-BY + other CC-BY/CC0)
            queries.append((f"{cname} [ES CC0]", dict(base_common, country="ES", license="CC0_1_0"), args.max_host_es))
            queries.append((f"{cname} [ES CC-BY]", dict(base_common, country="ES", license="CC_BY_4_0"), args.max_host_es))
        else:
            # Fungi: Spain full (all + explicit open passes) + SW Europe open passes (CC0 + CC-BY)
            queries.append((f"{cname} [ES CC0]", dict(base_common, country="ES", license="CC0_1_0"), args.max_per_query))
            queries.append((f"{cname} [ES CC-BY]", dict(base_common, country="ES", license="CC_BY_4_0"), args.max_per_query))
            queries.append((f"{cname} [ES ALL]", dict(base_common, country="ES"), args.max_per_query))
            for cc in countries:
                if cc == "ES":
                    continue
                queries.append((f"{cname} [{cc} CC0]", dict(base_common, country=cc, license="CC0_1_0"), args.max_per_query))
                queries.append((f"{cname} [{cc} CC-BY]", dict(base_common, country=cc, license="CC_BY_4_0"), args.max_per_query))

        for label, q_params, cap in queries:
            rows = client.fetch_occurrences(q_params, max_records=cap, sleep_s=args.sleep)
            kept = 0
            for r in rows:
                norm = normalize_gbif_occurrence(r, group, cname, tkey, zone_bboxes)
                if norm is not None:
                    raw_cleaned.append(norm)
                    kept += 1
            if rows:
                print(f"  [FETCH] {label:38s}: raw={len(rows):4d} kept={kept:4d}", flush=True)

    # 3. Deduplicate and segregate strictly by license
    all_records = deduplicate_records(raw_cleaned)
    open_records = [r for r in all_records if r["is_open_commercial"]]

    # 4. Fetch dataset titles/DOIs for CC BY attribution credits
    ds_counts = Counter(r["dataset_key"] for r in open_records if r.get("dataset_key"))
    ds_inat = {r["dataset_key"]: r["is_inaturalist"] for r in open_records if r.get("dataset_key")}
    ds_lic = {r["dataset_key"]: r["license"] for r in open_records if r.get("dataset_key")}
    credits_rows: List[Dict[str, Any]] = []
    for dkey, cnt in ds_counts.most_common():
        meta = client.dataset_metadata(dkey)
        credits_rows.append(
            {
                "dataset_key": dkey,
                "title": meta.get("title") or dkey,
                "license": ds_lic.get(dkey) or meta.get("license") or "UNKNOWN",
                "doi": meta.get("doi") or "",
                "url": meta.get("url") or f"https://www.gbif.org/dataset/{dkey}",
                "is_inaturalist": bool(ds_inat.get(dkey, False)),
                "record_count": int(cnt),
            }
        )

    # 5. Write output artifacts
    open_json_path = RAW_DIR / "niscalo_cardo_occurrences_open.json"
    open_csv_path = RAW_DIR / "niscalo_cardo_occurrences_open.csv"
    credits_csv_path = RAW_DIR / "niscalo_cardo_credits.csv"
    eval_all_json_path = RAW_DIR / "niscalo_cardo_occurrences_eval_all.json"
    audit_json_path = VALIDATION_DIR / "niscalo_cardo_dataset_audit.json"

    open_json_path.write_text(json.dumps(open_records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    csv_fields = [
        "gbif_id", "group", "scientific_name", "taxon_key", "country_code", "state_province", "locality",
        "lat", "lon", "uncertainty_m", "spatial_250m", "event_date", "year", "month", "has_exact_day",
        "season", "zone_id", "basis_of_record", "license", "is_open_commercial", "is_inaturalist",
        "is_plantnet", "is_anthos", "dataset_key", "dataset_name", "recorded_by",
    ]
    write_csv(open_csv_path, open_records, csv_fields)
    write_csv(
        credits_csv_path,
        credits_rows,
        ["dataset_key", "title", "license", "doi", "url", "is_inaturalist", "record_count"],
    )

    eval_payload = {
        "eval_only": True,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "notice": "Contains CC BY-NC records (e.g. Anthos, Observation.org, NC iNaturalist). Strictly for internal validation — NEVER commercial model training.",
        "count": len(all_records),
        "records": all_records,
    }
    eval_all_json_path.write_text(json.dumps(eval_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    audit = build_audit_summary(
        resolved_taxa=resolved_taxa,
        universe_counts=universe_counts,
        all_records=all_records,
        open_records=open_records,
        zone_ids=list(zone_bboxes.keys()),
    )
    audit["open_credits_dataset_count"] = len(credits_rows)
    audit_json_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== COLLECTION COMPLETE ===")
    print(f"Open commercial (CC0/CC-BY): {len(open_records)} rows -> {open_json_path}")
    print(f"Eval all (incl. NC):         {len(all_records)} rows -> {eval_all_json_path}")
    print(f"CC-BY credits datasets:      {len(credits_rows)} -> {credits_csv_path}")
    print(f"Audit summary:               {audit_json_path}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Descarga citas modernas (2010–2026) de los 4 Boletus en España y Portugal con licencia abierta verificada.

Filtra estrictamente en la API de GBIF a `license=CC0_1_0` y `license=CC_BY_4_0` (comerciales),
sin guardar nombres de observadores, redondeando coordenadas a 0,01° (~1 km) en la salida unificada.

Escribe (en `data/raw/`, fuera de git):
  - `data/raw/boletus_2010_2026_open.csv`
  - `data/raw/boletus_2010_2026_credits.csv`

Después basta ejecutar `python3 scripts/unify_citation_catalog.py` para incorporarlas al catálogo
versionado en `data/training/`.

Uso:  python3 scripts/fetch_modern_open_boletus.py
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Tuple
from urllib.parse import urlencode
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
API = "https://api.gbif.org/v1/"

SPECIES_GROUPS = {
    "edulis": "Boletus edulis",
    "pinophilus": "Boletus pinophilus",
    "aereus": "Boletus aereus",
    "reticulatus": "Boletus reticulatus",
}
OPEN_GBIF_LICENSES = ("CC0_1_0", "CC_BY_4_0")
INAT_DATASET_KEY = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
NOT_WILD = ("cultiv", "supermerc", "tienda", "comprad")

OUT_COLUMNS = [
    "gbif_id",
    "seta",
    "especie",
    "fecha",
    "anio",
    "lat",
    "lon",
    "pais",
    "precision_m",
    "tipo",
    "licencia",
    "es_inaturalist",
    "dataset_key",
]
CREDIT_COLUMNS = ["dataset_key", "title", "publisher", "license", "doi", "is_inaturalist", "record_count"]


def _get_json(path: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
    url = API + path
    if params:
        url += "?" + urlencode(params, doseq=True)
    last_err: Exception | None = None
    for wait in (0, 1, 3, 6):
        if wait:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Boletaria-CitationSync/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"GBIF error on {url}: {last_err}")


def _usable(rec: Dict[str, Any]) -> bool:
    days = {p[:10] for p in str(rec.get("eventDate", "")).split("/") if p}
    if len(days) != 1:
        return False
    day = next(iter(days))
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", day) or not rec.get("day") or day[5:] == "01-01":
        return False
    unc = rec.get("coordinateUncertaintyInMeters")
    if unc is not None and float(unc) > 15000:
        return False
    remarks = str(rec.get("occurrenceRemarks", "")).lower()
    if any(w in remarks for w in NOT_WILD):
        return False
    lat = rec.get("decimalLatitude")
    lon = rec.get("decimalLongitude")
    if lat is None or lon is None:
        return False
    if not (36.0 <= float(lat) <= 44.5 and -10.0 <= float(lon) <= 4.5):
        return False
    lic = str(rec.get("license") or "").lower()
    return ("zero" in lic or "/by/" in lic) and ("nc" not in lic)


def _fetch_slice(job: Tuple[str, int, str, str, str]) -> List[Tuple[str, Dict[str, Any]]]:
    group, taxon_key, country, years, lic = job
    out: List[Tuple[str, Dict[str, Any]]] = []
    offset = 0
    while True:
        page = _get_json(
            "occurrence/search",
            {
                "taxonKey": taxon_key,
                "country": country,
                "year": years,
                "license": lic,
                "hasCoordinate": "true",
                "hasGeospatialIssue": "false",
                "limit": 300,
                "offset": offset,
            },
        )
        for rec in page.get("results") or []:
            if _usable(rec):
                out.append((group, rec))
        offset += 300
        if page.get("endOfRecords") or offset >= 10000:
            return out


def _write_csv(path: Path, columns: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    taxon_keys: Dict[str, int] = {}
    for grp, sci_name in SPECIES_GROUPS.items():
        m = _get_json("species/match", {"name": sci_name, "strict": "true", "kingdom": "Fungi"})
        taxon_keys[grp] = int(m.get("acceptedUsageKey") or m["usageKey"])

    jobs = [
        (grp, tk, country, yr_span, lic)
        for grp, tk in taxon_keys.items()
        for country in ("ES", "PT")
        for yr_span in ("2010,2019", "2020,2026")
        for lic in OPEN_GBIF_LICENSES
    ]
    rows: List[Dict[str, Any]] = []
    seen: set = set()
    with ThreadPoolExecutor(6) as pool:
        for chunk in pool.map(_fetch_slice, jobs):
            for grp, rec in chunk:
                day = str(rec["eventDate"])[:10]
                lat, lon = float(rec["decimalLatitude"]), float(rec["decimalLongitude"])
                key = (grp, day, round(lat, 2), round(lon, 2))
                if key in seen:
                    continue
                seen.add(key)
                lic_raw = str(rec.get("license") or "").lower()
                lic_norm = "CC0" if "zero" in lic_raw else "CC BY"
                dk = str(rec.get("datasetKey") or "").strip()
                unc = rec.get("coordinateUncertaintyInMeters")
                rows.append(
                    {
                        "gbif_id": str(rec.get("key") or "").strip(),
                        "seta": grp,
                        "especie": str(rec.get("species") or SPECIES_GROUPS[grp]).strip(),
                        "fecha": day,
                        "anio": int(day[:4]),
                        "lat": round(lat, 4),
                        "lon": round(lon, 4),
                        "pais": str(rec.get("countryCode") or "ES").strip().upper(),
                        "precision_m": "" if unc is None else (int(unc) if float(unc).is_integer() else round(float(unc), 1)),
                        "tipo": "herbario" if rec.get("basisOfRecord") == "PRESERVED_SPECIMEN" else "observacion",
                        "licencia": lic_norm,
                        "es_inaturalist": 1 if dk == INAT_DATASET_KEY else 0,
                        "dataset_key": dk,
                    }
                )

    rows.sort(key=lambda r: (r["seta"], r["fecha"], r["gbif_id"]))
    _write_csv(RAW_DIR / "boletus_2010_2026_open.csv", OUT_COLUMNS, rows)

    ds_counts = Counter(r["dataset_key"] for r in rows if r["dataset_key"])
    ds_lic = {}
    for r in rows:
        if r["dataset_key"] and r["dataset_key"] not in ds_lic:
            ds_lic[r["dataset_key"]] = r["licencia"]

    def _fetch_credit(item: Tuple[str, int]) -> Dict[str, Any]:
        dk, cnt = item
        title, publisher, doi = dk, "", ""
        try:
            ds = _get_json(f"dataset/{dk}")
            title = str(ds.get("title") or dk).strip()
            doi = str(ds.get("doi") or "").strip()
            org_key = ds.get("publishingOrganizationKey")
            if org_key:
                org = _get_json(f"organization/{org_key}")
                publisher = str(org.get("title") or "").strip()
        except Exception:
            pass
        return {
            "dataset_key": dk,
            "title": title,
            "publisher": publisher,
            "license": ds_lic.get(dk, "CC BY"),
            "doi": doi,
            "is_inaturalist": "True" if dk == INAT_DATASET_KEY else "False",
            "record_count": cnt,
        }

    with ThreadPoolExecutor(6) as pool:
        credits = list(pool.map(_fetch_credit, ds_counts.most_common()))
    _write_csv(RAW_DIR / "boletus_2010_2026_credits.csv", CREDIT_COLUMNS, credits)

    print("Fetched open modern Boletus (2010-2026):", len(rows))
    print("  by species:", dict(Counter(r["seta"] for r in rows)))
    print("  by license:", dict(Counter(r["licencia"] for r in rows)))
    print("  without iNaturalist:", sum(1 for r in rows if not r["es_inaturalist"]))
    print("  datasets:", len(credits))


if __name__ == "__main__":
    main()

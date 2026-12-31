#!/usr/bin/env python3
"""Guarda las citas de GBIF anteriores a 2010 para entrenar en el futuro, separadas por lo que permite su licencia.

Escribe en `data/training/`:
  - `citas_libres_1975_2009.csv`: CC0 y CC BY. Sirven para AJUSTAR modelos. Sitio redondeado a 0,01° (1 km).
  - `citas_solo_examen_1975_2009.csv`: licencia no comercial. Solo el número de GBIF: sirven para EXAMINAR y no
    se copian en el repositorio. Este guion las vuelve a bajar en `data/raw/citas/`, fuera de git.
  - `citas_libres_creditos.csv`: a quién hay que citar.
No guarda nombres de personas. Cada cita lleva su calidad, para poder dar menos peso a las dudosas.

Uso:  pip install requests && python3 scripts/build_citation_store.py
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import re
import time

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT, RAW = ROOT / "data" / "training", ROOT / "data" / "raw" / "citas"
API = "https://api.gbif.org/v1/"
FIRST, LAST = 1975, 2009
GROUPS = {
    "edulis": ["Boletus edulis"], "pinophilus": ["Boletus pinophilus"], "aereus": ["Boletus aereus"], "reticulatus": ["Boletus reticulatus"],
    "niscalo": ["Lactarius deliciosus", "Lactarius sanguifluus", "Lactarius vinosus", "Lactarius quieticolor", "Lactarius semisanguifluus"],
    "cardo": ["Pleurotus eryngii"], "colmenillas": ["Morchella"],
}
NOT_WILD = ("cultiv", "supermerc", "tienda", "comprad")
COLUMNS = ["seta", "especie", "fecha", "lat", "lon", "pais", "precision_m", "tipo", "otras_setas_ese_dia", "licencia", "gbif_id", "dataset"]


def get(path: str, **params):
    for wait in (0, 1, 3, 8, 20):
        time.sleep(wait)
        try:
            r = requests.get(API + path, params=params, timeout=90)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as exc:
            error = exc
    raise error


def usable(x: dict) -> bool:
    days = {p[:10] for p in str(x.get("eventDate", "")).split("/")}
    day = min(days)
    return (
        len(days) == 1 and re.fullmatch(r"\d{4}-\d\d-\d\d", day) is not None and bool(x.get("day")) and day[5:] != "01-01"
        and (x.get("coordinateUncertaintyInMeters") or 0) <= 15000
        and not any(w in str(x.get("occurrenceRemarks", "")).lower() for w in NOT_WILD)
        and 36 <= x["decimalLatitude"] <= 44.5 and -10 <= x["decimalLongitude"] <= 4.5
    )


def fetch(job: tuple) -> list:
    group, key, country, years = job
    out, offset = [], 0
    while True:
        page = get("occurrence/search", taxonKey=key, country=country, year=years, hasCoordinate="true", hasGeospatialIssue="false", limit=300, offset=offset)
        out += [(group, x) for x in page["results"] if usable(x)]
        offset += 300
        if page["endOfRecords"]:
            return out


def species_that_day(place: tuple) -> int:
    """Especies de hongos citadas ese día a menos de 2 km: 10 o más suele ser una excursión con fecha fija."""
    day, lat, lon = place
    page = get("occurrence/search", taxonKey=5, eventDate=day, geoDistance=f"{lat},{lon},2km", limit=0, facet="speciesKey", facetLimit=60)
    return len(page["facets"][0]["counts"]) if page["facets"] else 0


def write(path: Path, columns: list, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    keys = {}
    for group, names in GROUPS.items():
        found = [get("species/match", name=n, strict="true", kingdom="Fungi") for n in names]
        keys[group] = [m.get("acceptedUsageKey") or m["usageKey"] for m in found]
    jobs = [(g, k, c, y) for g, ks in keys.items() for k in ks for c in ("ES", "PT") for y in (f"{FIRST},1999", "2000,2005", f"2006,{LAST}")]
    rows, seen = [], set()
    with ThreadPoolExecutor(8) as pool:
        for group, x in (r for chunk in pool.map(fetch, jobs) for r in chunk):
            day, lat, lon = str(x["eventDate"])[:10], x["decimalLatitude"], x["decimalLongitude"]
            key = (group, day, round(lat, 2), round(lon, 2))
            if key in seen:
                continue
            seen.add(key)
            lic = x.get("license", "")
            rows.append({"seta": group, "especie": x.get("species", ""), "fecha": day, "lat": round(lat, 2), "lon": round(lon, 2), "pais": x["countryCode"],
                         "precision_m": x.get("coordinateUncertaintyInMeters", ""), "tipo": "herbario" if x.get("basisOfRecord") == "PRESERVED_SPECIMEN" else "observacion",
                         "licencia": "CC0" if "zero" in lic else "CC BY" if "/by/" in lic else "CC BY-NC", "gbif_id": x["key"], "dataset": x["datasetKey"], "_lat": lat, "_lon": lon})
    place = lambda r: (r["fecha"], round(r["_lat"], 3), round(r["_lon"], 3))  # noqa: E731
    outings = sorted({place(r) for r in rows})
    with ThreadPoolExecutor(14) as pool:
        others = dict(zip(outings, pool.map(species_that_day, outings)))
    for row in rows:
        row["otras_setas_ese_dia"] = max(0, others[place(row)] - 1)
    rows.sort(key=lambda r: (r["seta"], r["fecha"], r["gbif_id"]))
    free = [r for r in rows if r["licencia"] != "CC BY-NC"]
    exam = [r for r in rows if r["licencia"] == "CC BY-NC"]
    write(OUT / "citas_libres_1975_2009.csv", COLUMNS, free)
    write(OUT / "citas_solo_examen_1975_2009.csv", ["seta", "gbif_id", "dataset"], exam)
    write(RAW / "citas_solo_examen_1975_2009.csv", COLUMNS, exam)
    credits = []
    for key, n in Counter(r["dataset"] for r in free).most_common():
        d = get(f"dataset/{key}")
        org = get(f"organization/{d['publishingOrganizationKey']}")
        credits.append({"dataset": key, "titulo": d["title"].strip(), "entidad": org["title"].strip(), "doi": d.get("doi", ""), "citas_usadas": n})
    write(OUT / "citas_libres_creditos.csv", ["dataset", "titulo", "entidad", "doi", "citas_usadas"], credits)
    for name, part in (("libres", free), ("solo examen", exam)):
        print(name, len(part), dict(Counter(r["seta"] for r in part)))


if __name__ == "__main__":
    main()

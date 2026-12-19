#!/usr/bin/env python3
"""Download public GBIF Boletus occurrences and IDECyL open-data metadata for Soria & Segovia (CyL)."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

SPECIES_TAXON_KEYS = {
    "edulis": ("Boletus edulis", 5240413),
    "pinophilus": ("Boletus pinophilus", 5240405),
    "aereus": ("Boletus aereus", 5240340),
    "reticulatus": ("Boletus reticulatus", 5240376),
}

ZONE_BBOXES = {
    "soria_pinar_grande": {"province": "Soria", "min_lon": -3.02, "max_lon": -2.74, "min_lat": 41.74, "max_lat": 41.91},
    "soria_urbion": {"province": "Soria", "min_lon": -2.96, "max_lon": -2.68, "min_lat": 41.90, "max_lat": 42.06},
    "segovia_montes": {"province": "Segovia", "min_lon": -4.12, "max_lon": -3.82, "min_lat": 40.81, "max_lat": 40.96},
}

# Wider province-level boxes for ML calibration & species distribution modeling
SEARCH_BBOXES = {
    "Soria": {"min_lon": -3.45, "max_lon": -1.80, "min_lat": 41.05, "max_lat": 42.15},
    "Segovia": {"min_lon": -4.60, "max_lon": -3.20, "min_lat": 40.65, "max_lat": 41.60},
    "Castilla_y_Leon_Sierra": {"min_lon": -5.60, "max_lon": -2.30, "min_lat": 40.25, "max_lat": 42.35},
}

IDECYL_CATALOG_SEARCHES = [
    "https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets?where=search(micologia)&limit=10",
    "https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets?where=search(acotados)&limit=10",
]


def _http_get_json(url: str, timeout: int = 25) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "BoletariaResearch/0.4 (+https://boletaria.es)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _assign_zone_id(lon: float, lat: float) -> Optional[str]:
    for zid, b in ZONE_BBOXES.items():
        if b["min_lon"] <= lon <= b["max_lon"] and b["min_lat"] <= lat <= b["max_lat"]:
            return zid
    return None


def _fetch_gbif_for_species_and_province(
    sp_code: str,
    sci_name: str,
    province_label: str,
    bbox: Dict[str, float],
    max_records: int = 600,
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    offset = 0
    limit = 300
    while offset < max_records:
        params = {
            "scientificName": sci_name,
            "country": "ES",
            "hasCoordinate": "true",
            "hasGeospatialIssue": "false",
            "decimalLatitude": f"{bbox['min_lat']},{bbox['max_lat']}",
            "decimalLongitude": f"{bbox['min_lon']},{bbox['max_lon']}",
            "limit": str(limit),
            "offset": str(offset),
        }
        url = "https://api.gbif.org/v1/occurrence/search?" + urllib.parse.urlencode(params)
        data = _http_get_json(url, timeout=30)
        results = data.get("results") or []
        if not results:
            break
        for r in results:
            lat = r.get("decimalLatitude")
            lon = r.get("decimalLongitude")
            if lat is None or lon is None:
                continue
            lat_f, lon_f = float(lat), float(lon)
            ev_date = str(r.get("eventDate") or "")[:10]
            year = r.get("year")
            month = r.get("month")
            if (not year or not month) and len(ev_date) >= 7:
                try:
                    year = int(ev_date[:4])
                    month = int(ev_date[5:7])
                except ValueError:
                    pass
            state_prov = str(r.get("stateProvince") or "").strip()
            zone_id = _assign_zone_id(lon_f, lat_f)
            records.append(
                {
                    "gbif_id": r.get("key"),
                    "species": sp_code,
                    "scientific_name": sci_name,
                    "lat": round(lat_f, 6),
                    "lon": round(lon_f, 6),
                    "coordinate_uncertainty_m": r.get("coordinateUncertaintyInMeters"),
                    "event_date": ev_date or None,
                    "year": int(year) if year is not None else None,
                    "month": int(month) if month is not None else None,
                    "province_query": province_label,
                    "state_province": state_prov or None,
                    "locality": r.get("locality") or r.get("municipality") or None,
                    "zone_id": zone_id,
                    "basis_of_record": r.get("basisOfRecord"),
                    "dataset_key": r.get("datasetKey"),
                }
            )
        if data.get("endOfRecords") or len(results) < limit:
            break
        offset += limit
    return records


def _fetch_idecyl_metadata() -> Dict[str, Any]:
    found: Dict[str, Any] = {
        "queried_at": datetime.now(timezone.utc).isoformat(),
        "datasets": [],
        "manual_portal_urls": [
            "https://datosabiertos.jcyl.es/web/jcyl/set/es/medio-ambiente/micologia-zonas-reguladas/1284898140417",
            "https://idecyl.jcyl.es/geoserver/wms?request=GetCapabilities",
            "https://idecyl.jcyl.es/geoserver/wfs?request=GetCapabilities",
            "https://www.miteco.gob.es/es/biodiversidad/servicios/banco-datos-naturaleza/informacion-disponible/mfe25.html",
        ],
    }
    seen_ids = set()
    for url in IDECYL_CATALOG_SEARCHES:
        try:
            res = _http_get_json(url, timeout=20)
            for ds in res.get("results") or []:
                ds_id = ds.get("dataset_id")
                if not ds_id or ds_id in seen_ids:
                    continue
                seen_ids.add(ds_id)
                metas = ds.get("metas") or {}
                default_meta = metas.get("default") or {}
                found["datasets"].append(
                    {
                        "dataset_id": ds_id,
                        "title": default_meta.get("title"),
                        "description": (default_meta.get("description") or "")[:400],
                        "modified": default_meta.get("modified"),
                        "publisher": default_meta.get("publisher"),
                        "export_geojson_url": f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{ds_id}/exports/geojson",
                        "export_shp_url": f"https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/{ds_id}/exports/shp",
                    }
                )
        except Exception as exc:
            found.setdefault("errors", []).append(f"{url}: {exc}")
    return found


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    seen_keys = set()
    all_records: List[Dict[str, Any]] = []
    errors: List[str] = []

    for prov_label, bbox in SEARCH_BBOXES.items():
        for sp_code, (sci_name, _tkey) in SPECIES_TAXON_KEYS.items():
            max_rec = 600 if prov_label != "Castilla_y_Leon_Sierra" else 600
            try:
                recs = _fetch_gbif_for_species_and_province(
                    sp_code, sci_name, prov_label, bbox, max_records=max_rec
                )
                added = 0
                for rec in recs:
                    k = rec.get("gbif_id")
                    if k is not None and k in seen_keys:
                        continue
                    if k is not None:
                        seen_keys.add(k)
                    all_records.append(rec)
                    added += 1
                print(f"[GBIF] {prov_label} / {sci_name}: {added} nuevos registros (raw {len(recs)})")
            except Exception as exc:
                msg = f"GBIF {prov_label}/{sci_name}: {exc}"
                print("[WARN]", msg)
                errors.append(msg)

    # Save JSON & CSV
    json_path = RAW_DIR / "ml_cyl_boletus_occurrences.json"
    csv_path = RAW_DIR / "ml_cyl_boletus_occurrences.csv"
    summary_path = RAW_DIR / "ml_cyl_dataset_summary.json"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_records, f, ensure_ascii=False, indent=2)

    fieldnames = [
        "gbif_id",
        "species",
        "scientific_name",
        "lat",
        "lon",
        "coordinate_uncertainty_m",
        "event_date",
        "year",
        "month",
        "province_query",
        "state_province",
        "locality",
        "zone_id",
        "basis_of_record",
        "dataset_key",
    ]
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_records)

    idecyl_meta = _fetch_idecyl_metadata()

    by_species = Counter(r["species"] for r in all_records)
    by_zone = Counter(r["zone_id"] or "fuera_comarca_activa" for r in all_records)
    by_month = Counter(r["month"] for r in all_records if r.get("month"))
    by_year = Counter(r["year"] for r in all_records if r.get("year") and r["year"] >= 2010)
    by_prov = Counter(r["province_query"] for r in all_records)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_occurrences": len(all_records),
        "by_species": dict(sorted(by_species.items())),
        "by_zone_id": dict(sorted(by_zone.items())),
        "by_province_query": dict(sorted(by_prov.items())),
        "by_month": {str(k): v for k, v in sorted(by_month.items())},
        "by_year_2010_plus": {str(k): v for k, v in sorted(by_year.items())},
        "output_files": {
            "json": str(json_path.relative_to(ROOT)),
            "csv": str(csv_path.relative_to(ROOT)),
        },
        "idecyl_open_data": idecyl_meta,
        "scientific_benchmark_references": [
            {
                "title": "Martínez-Peña et al. (2012) — Productivity of Boletus edulis and Lactarius deliciosus in Pinar Grande (Soria, Pinus sylvestris)",
                "institution": "Cesefor / European Mycological Institute (Soria)",
                "scope": "Parcelas permanentes de Pinus sylvestris en Pinar Grande (Soria). Series multianuales de producción (kg/ha), área basimétrica, edad de masa, precipitación y temperatura.",
                "key_ecological_signals": {
                    "optimal_host": "Pinus sylvestris (rodales adultos > 40 años, FCC 55–80%)",
                    "optimal_rain_window_mm": "60–140 mm acumulados 10–30 días antes del pico otoñal",
                    "optimal_temp_band_c": "8–16 °C media con descenso nocturno suave (choque térmico)",
                    "season_peak_months": [9, 10, 11],
                },
            },
            {
                "title": "Decreto 31/2017 de Castilla y León — Regulación del recurso micológico silvestre",
                "institution": "Junta de Castilla y León (BOCYL 9/10/2017)",
                "rules": "Cesta aireada obligatoria, navaja, prohibido rastrillos y recolección nocturna; 3 kg/día en montes libres, 5 kg/día recreativo en la mayoría de acotados/parques.",
            },
        ],
        "errors": errors,
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"OK: {len(all_records)} citas guardadas en {json_path} y {csv_path}")
    print(f"OK: resumen + metadatos IDECyL ({len(idecyl_meta.get('datasets', []))} datasets) en {summary_path}")


if __name__ == "__main__":
    main()

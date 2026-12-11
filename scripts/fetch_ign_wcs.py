#!/usr/bin/env python3
"""Fetch real external open data (IGN WCS MDT, Open-Meteo ERA5-Land, GBIF Boletus occurrences)."""

import argparse
import json
from pathlib import Path
import requests

from boletus_madrid.config import DATA_DIR, load_pilot_config
from boletus_madrid.weather.gbif import fetch_madrid_boletus_occurrences
from boletus_madrid.weather.open_meteo import fetch_open_meteo_series


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch live open geospatial & meteorological datasets.")
    parser.add_argument("--open-meteo", action="store_true", help="Fetch ERA5-Land / Forecast series via Open-Meteo.")
    parser.add_argument("--date", default="2026-10-18", help="Target date YYYY-MM-DD for Open-Meteo.")
    parser.add_argument("--gbif", action="store_true", help="Fetch GBIF/iNaturalist Boletus records in Madrid.")
    parser.add_argument("--ign-wcs", action="store_true", help="Download IGN MDT GeoTIFF slice via IDEE WCS.")
    args = parser.parse_args()

    cfg = load_pilot_config()
    b = cfg.bbox_wgs84

    if args.open_meteo:
        lat_c = 0.5 * (b.min_lat + b.max_lat)
        lon_c = 0.5 * (b.min_lon + b.max_lon)
        series = fetch_open_meteo_series(lat_c, lon_c, args.date)
        print(f"[Open-Meteo] Descargados {len(series.dates)} días ({series.source}). "
              f"Lluvia total: {series.precip_mm.sum():.1f} mm | T suelo última: {series.soil_temp_c[-1]:.1f} °C")

    if args.gbif:
        out_path = DATA_DIR / "validation" / "gbif_boletus_madrid.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        all_recs = []
        for sp in ("Boletus edulis", "Boletus pinophilus", "Boletus aereus", "Boletus reticulatus"):
            recs = fetch_madrid_boletus_occurrences(sp)
            print(f"[GBIF] {sp}: {len(recs)} ocurrencias filtradas en Madrid")
            all_recs.extend(recs)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(all_recs, f, indent=2)
        print(f"Guardado en {out_path}")

    if args.ign_wcs:
        out_tif = DATA_DIR / "raw" / "ign_mdt_pilot.tif"
        out_tif.parent.mkdir(parents=True, exist_ok=True)
        params = {
            "SERVICE": "WCS",
            "VERSION": "2.0.1",
            "REQUEST": "GetCoverage",
            "CoverageId": "Elevacion25830_25",
            "FORMAT": "image/tiff",
            "SUBSET": [f"Long({b.min_lon},{b.max_lon})", f"Lat({b.min_lat},{b.max_lat})"],
        }
        url = cfg.data_sources["ign_mdt_wcs_url"]
        print(f"[IGN WCS] Solicitando MDT a {url}...")
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        out_tif.write_bytes(resp.content)
        print(f"[IGN WCS] Guardado GeoTIFF en {out_tif} ({len(resp.content) // 1024} KB)")


if __name__ == "__main__":
    main()

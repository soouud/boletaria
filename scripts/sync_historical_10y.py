#!/usr/bin/env python3
"""Superseded by build_climate_archive.py, whose files ship with the code and win over these.

Download and cache 10-year daily weather archives (2016-2025) for all Boletaria zones.

Uses Open-Meteo ERA5 reanalysis archive (one fast HTTP call per zone) and stores compact
daily JSON files in `data/weather_cache/historical_10y/{zone_id}_2016_2025.json` so
Boletaria can compute genuine 2-year, 5-year, and 10-year historical Boletaculo curves
and inter-annual confidence bands without any runtime network dependency.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config


HIST_10Y_DIR = DATA_DIR / "weather_cache" / "historical_10y"


def fetch_zone_10y_archive(
    lat: float,
    lon: float,
    start_year: int = 2016,
    end_year: int = 2025,
    timeout: float = 30.0,
) -> dict:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "start_date": f"{start_year}-01-01",
        "end_date": f"{end_year}-12-31",
        "daily": ",".join([
            "temperature_2m_mean",
            "temperature_2m_min",
            "precipitation_sum",
            "et0_fao_evapotranspiration",
            "wind_speed_10m_mean",
        ]),
        "timezone": "Europe/Madrid",
    }
    last_exc = None
    for attempt in range(4):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 429 and attempt < 3:
                time.sleep(10.0 * (attempt + 1))
                continue
            resp.raise_for_status()
            payload = resp.json()
            daily = payload.get("daily", {})
            times = daily.get("time", [])
            if not times:
                raise RuntimeError("Empty daily series returned by archive API")
            t_mean = daily.get("temperature_2m_mean", [])
            t_min = daily.get("temperature_2m_min", [])
            precip = daily.get("precipitation_sum", [])
            et0 = daily.get("et0_fao_evapotranspiration", [])
            wind = daily.get("wind_speed_10m_mean", [])
            records = {}
            for i, d_iso in enumerate(times):
                tm = t_mean[i] if i < len(t_mean) else None
                tn = t_min[i] if i < len(t_min) else None
                pr = precip[i] if i < len(precip) else None
                et = et0[i] if i < len(et0) else None
                wi = wind[i] if i < len(wind) else None
                records[str(d_iso)[:10]] = [
                    round(float(tm), 2) if tm is not None else None,
                    round(float(tn), 2) if tn is not None else None,
                    round(max(0.0, float(pr)), 2) if pr is not None else 0.0,
                    round(max(0.0, float(wi)), 1) if wi is not None else 10.0,
                    round(max(0.2, float(et)), 2) if et is not None else 2.0,
                ]
            return {
                "start_year": start_year,
                "end_year": end_year,
                "elevation_m": float(payload.get("elevation", 1250.0)),
                "fields": ["temp_2m_c", "temp_min_c", "precip_mm", "wind_kmh", "et0_mm"],
                "records": records,
            }
        except Exception as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
    raise last_exc or RuntimeError("Archive download failed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download 10-year daily weather archive for Boletaria zones.")
    parser.add_argument("--start-year", type=int, default=2016)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--force", action="store_true", help="Re-download even if cached file already exists.")
    args = parser.parse_args()

    HIST_10Y_DIR.mkdir(parents=True, exist_ok=True)
    zones = load_zones_config()
    print(f"Downloading {args.start_year}-{args.end_year} daily archives for {len(zones)} zones -> {HIST_10Y_DIR}")

    ok = 0
    for idx, (zid, zcfg) in enumerate(zones.items()):
        out_path = HIST_10Y_DIR / f"{zid}_{args.start_year}_{args.end_year}.json"
        if out_path.exists() and not args.force:
            print(f"  [CACHED] {zid:20s} -> {out_path.name}")
            ok += 1
            continue
        lat_c = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
        lon_c = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)
        try:
            data = fetch_zone_10y_archive(lat_c, lon_c, start_year=args.start_year, end_year=args.end_year)
            tmp = out_path.with_suffix(f".tmp.{os.getpid()}")
            tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, out_path)
            n_days = len(data["records"])
            ok += 1
            print(f"  [OK]     {zid:20s} {n_days} days (elev={data['elevation_m']:.0f} m)")
        except Exception as exc:
            print(f"  [ERR]    {zid:20s} -> {exc}")
        if idx < len(zones) - 1:
            time.sleep(3.5)

    print(f"\nCompleted {ok}/{len(zones)} zones.")


if __name__ == "__main__":
    main()

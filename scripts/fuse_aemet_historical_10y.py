#!/usr/bin/env python3
"""Download real 2016-2025 daily AEMET station climatology for all 8 Boletaria zones
and fuse it into `data/weather_cache/historical_10y/{zone_id}_2016_2025.json`.

Also saves raw station records in `data/weather_cache/aemet_historical/aemet_hist_{idema}_2010_2026.json`
so monthly climatology & validation scripts automatically benefit too.

Every station is anchored to `ref_station.elev_m` (exact same reference elevation as live
Motor Boletaria). Any missing AEMET sensor days are seamlessly gap-filled using the existing
ERA5 10-year archive lapse-adjusted to `station_elev_m`.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.weather.aemet import AEMETClient, parse_aemet_float


HIST_10Y_DIR = DATA_DIR / "weather_cache" / "historical_10y"
AEMET_HIST_DIR = DATA_DIR / "weather_cache" / "aemet_historical"


def _fetch_chunk_with_retry(client: AEMETClient, idema: str, s_iso: str, e_iso: str) -> List[Dict[str, Any]]:
    for attempt in range(4):
        try:
            raw = client.get_station_daily(idema, s_iso, e_iso)
            return raw if isinstance(raw, list) else []
        except Exception as exc:
            msg = str(exc)
            if "429" in msg or "limite" in msg.lower():
                wait_s = 12.0 * (attempt + 1)
                print(f"      [429] {idema} {s_iso}..{e_iso} -> esperando {wait_s:.0f}s...", flush=True)
                time.sleep(wait_s)
                continue
            if "404" in msg or "No hay datos" in msg:
                return []
            if attempt < 3:
                time.sleep(3.0 * (attempt + 1))
                continue
            print(f"      [WARN] {idema} {s_iso}..{e_iso}: {msg[:110]}", flush=True)
            return []
    return []


def download_station_aemet_years(
    client: AEMETClient,
    idema: str,
    start_year: int = 2016,
    end_year: int = 2025,
    delay_s: float = 1.05,
) -> Dict[str, Dict[str, float]]:
    """Incrementally download 4-month chunks from AEMET OpenData and persist per station."""
    AEMET_HIST_DIR.mkdir(parents=True, exist_ok=True)
    out_file = AEMET_HIST_DIR / f"aemet_hist_{idema}_2010_2026.json"
    records: Dict[str, Dict[str, float]] = {}
    if out_file.exists():
        try:
            loaded = json.loads(out_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                records = loaded
        except json.JSONDecodeError:
            records = {}

    today_iso = date.today().isoformat()
    for yr in range(start_year, end_year + 1):
        existing_yr = sum(1 for d in records if d.startswith(f"{yr}-"))
        if existing_yr >= 330:
            continue

        # 2 chunks of 6 months (AEMET OpenData allows up to 6 months per request -> halves API calls!)
        chunks = [
            (f"{yr}-01-01", min(f"{yr}-06-30", today_iso)),
            (f"{yr}-07-01", min(f"{yr}-12-31", today_iso)),
        ]
        added_yr = 0
        for s_iso, e_iso in chunks:
            if s_iso > e_iso:
                continue
            raw = _fetch_chunk_with_retry(client, idema, s_iso, e_iso)
            for rec in raw:
                d_str = rec.get("fecha")
                if not d_str:
                    continue
                entry: Dict[str, float] = {}
                prec = parse_aemet_float(rec.get("prec"))
                tmed = parse_aemet_float(rec.get("tmed"))
                tmin = parse_aemet_float(rec.get("tmin"))
                tmax = parse_aemet_float(rec.get("tmax"))
                vel = parse_aemet_float(rec.get("velmedia"))
                if prec is not None:
                    entry["precip_mm"] = round(max(0.0, prec), 2)
                if tmed is not None:
                    entry["temp_2m_c"] = round(tmed, 2)
                if tmin is not None:
                    entry["tmin_c"] = round(tmin, 2)
                if tmax is not None:
                    entry["tmax_c"] = round(tmax, 2)
                if vel is not None:
                    entry["wind_kmh"] = round(max(0.0, vel * 3.6), 1)
                if entry:
                    records[d_str] = entry
                    added_yr += 1
            time.sleep(delay_s)

        if records:
            tmp = out_file.with_suffix(f".tmp.{os.getpid()}")
            tmp.write_text(json.dumps(records, sort_keys=True, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, out_file)

    return records


def fuse_zone_archive(
    zid: str,
    station_elev_m: float,
    station_idema: str,
    station_name: str,
    aemet_recs: Dict[str, Dict[str, float]],
    start_year: int = 2016,
    end_year: int = 2025,
) -> Dict[str, Any]:
    """Fuse real AEMET station observations onto the complete 2016-2025 zone archive."""
    base_path = HIST_10Y_DIR / f"{zid}_{start_year}_{end_year}.json"
    if not base_path.exists():
        raise FileNotFoundError(f"Base 10y archive missing: {base_path} (run build_climate_archive.py first)")

    base = json.loads(base_path.read_text(encoding="utf-8"))
    # Keep pristine base elevation if already fused previously
    base_era5_elev = float(base.get("era5_elevation_m", base.get("elevation_m", 1250.0)))
    lapse_to_station = -0.0065 * (station_elev_m - base_era5_elev)
    base_records: Dict[str, List[Any]] = base["records"]

    # If this file was already fused once, don't double-apply lapse on fallback rows
    already_at_station = bool(base.get("aemet_fused", False))

    fused_records: Dict[str, List[Any]] = {}
    n_total = 0
    n_aemet_temp = 0
    n_aemet_tmin = 0
    n_aemet_prec = 0
    n_aemet_any = 0

    for d_iso, rec in sorted(base_records.items()):
        n_total += 1
        base_t = float(rec[0]) if rec[0] is not None else 10.0
        base_tn = float(rec[1]) if rec[1] is not None else (base_t - 4.0)
        base_p = max(0.0, float(rec[2])) if rec[2] is not None else 0.0
        base_w = max(0.0, float(rec[3])) if rec[3] is not None else 10.0
        base_et0 = max(0.2, float(rec[4])) if rec[4] is not None else 2.0

        if not already_at_station:
            base_t = base_t + lapse_to_station
            base_tn = base_tn + lapse_to_station

        ae = aemet_recs.get(d_iso)
        used_any = False
        if ae:
            if ae.get("temp_2m_c") is not None:
                base_t = float(ae["temp_2m_c"])
                n_aemet_temp += 1
                used_any = True
            if ae.get("tmin_c") is not None:
                base_tn = float(ae["tmin_c"])
                n_aemet_tmin += 1
                used_any = True
            elif ae.get("temp_2m_c") is not None and base_tn > base_t:
                base_tn = base_t - 3.5
            if ae.get("precip_mm") is not None:
                base_p = max(0.0, float(ae["precip_mm"]))
                n_aemet_prec += 1
                used_any = True
            if ae.get("wind_kmh") is not None:
                base_w = max(0.0, float(ae["wind_kmh"]))
                used_any = True
        if used_any:
            n_aemet_any += 1

        fused_records[d_iso] = [
            round(base_t, 2),
            round(base_tn, 2),
            round(base_p, 2),
            round(base_w, 1),
            round(base_et0, 2),
        ]

    cov_any = round(100.0 * n_aemet_any / max(1, n_total), 1)
    cov_t = round(100.0 * n_aemet_temp / max(1, n_total), 1)
    cov_p = round(100.0 * n_aemet_prec / max(1, n_total), 1)

    fused_payload = {
        "start_year": start_year,
        "end_year": end_year,
        "elevation_m": round(station_elev_m, 1),
        "era5_elevation_m": round(base_era5_elev, 1),
        "aemet_fused": True,
        "station_idema": station_idema,
        "station_name": station_name,
        "aemet_coverage_pct": cov_any,
        "aemet_temp_coverage_pct": cov_t,
        "aemet_precip_coverage_pct": cov_p,
        "fields": ["temp_2m_c", "temp_min_c", "precip_mm", "wind_kmh", "et0_mm"],
        "records": fused_records,
    }
    tmp = base_path.with_suffix(f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(fused_payload, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, base_path)

    return {
        "zone_id": zid,
        "station": f"{station_name} ({station_idema}, {station_elev_m:.0f} m)",
        "total_days": n_total,
        "aemet_days": n_aemet_any,
        "aemet_coverage_pct": cov_any,
        "aemet_temp_pct": cov_t,
        "aemet_precip_pct": cov_p,
        "file_kb": round(base_path.stat().st_size / 1024.0, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download & fuse 2016-2025 AEMET station records into 10y archives.")
    parser.add_argument("--start-year", type=int, default=2016)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--zones", type=str, default="", help="Comma-separated subset of zones (default: all).")
    parser.add_argument("--delay", type=float, default=1.05, help="Seconds between AEMET requests (default: 1.05).")
    args = parser.parse_args()

    client = AEMETClient(timeout=25.0)
    if not client.is_configured:
        raise SystemExit("AEMET_API_KEY no configurada o caducada.")

    zones = load_zones_config()
    selected = [z.strip() for z in args.zones.split(",") if z.strip()] or list(zones.keys())
    print(f"Fusing AEMET {args.start_year}-{args.end_year} for {len(selected)} zones...", flush=True)

    summary = []
    for zid in selected:
        zcfg = zones.get(zid)
        if not zcfg or not zcfg.ref_station:
            print(f"  [SKIP] {zid}", flush=True)
            continue
        st = zcfg.ref_station
        idema = str(st["idema"])
        st_name = str(st.get("name", idema))
        st_elev = float(st.get("elev_m", 1159.0))
        print(f"  -> {zid:20s} | {st_name} ({idema}, {st_elev:.0f} m)...", flush=True)
        ae_recs = download_station_aemet_years(
            client,
            idema,
            start_year=args.start_year,
            end_year=args.end_year,
            delay_s=args.delay,
        )
        res = fuse_zone_archive(
            zid=zid,
            station_elev_m=st_elev,
            station_idema=idema,
            station_name=st_name,
            aemet_recs=ae_recs,
            start_year=args.start_year,
            end_year=args.end_year,
        )
        summary.append(res)
        print(
            f"     [OK] {zid:20s} AEMET={res['aemet_coverage_pct']:5.1f}% "
            f"(T={res['aemet_temp_pct']:5.1f}%, P={res['aemet_precip_pct']:5.1f}%) | {res['file_kb']} KB",
            flush=True,
        )

    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

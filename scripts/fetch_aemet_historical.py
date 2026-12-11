#!/usr/bin/env python3
"""Download historical daily climatology (6-month chunks) from AEMET OpenData for the 4 Madrid stations.

Fetches full calendar years (H1 Jan-Jun + H2 Jul-Dec) for every (station, year) present in the
Madrid GBIF validation dataset (plus 2025-2026) and persists incrementally with polite 429 backoff.
"""

from datetime import date
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.weather.aemet import AEMETClient, parse_aemet_float


def collect_needed_station_years() -> dict:
    """Identify every (zone_id -> sorted set of years) needed by in-zone GBIF records."""
    gbif_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
    recs = json.loads(gbif_path.read_text(encoding="utf-8"))
    eng = MultiZoneEngine()
    needed = {zid: set() for zid in eng.engines}
    for r in recs:
        yr = int(r["eventDate"][:4])
        if yr < 2010 or yr > 2026:
            continue
        insp = eng.inspect_point(r["lon"], r["lat"], species=r["species_key"], target_date="2026-10-18", scenario="autumn_bloom")
        if insp.get("in_bounds"):
            needed[insp["zone_id"]].add(yr)
    # Also ensure recent years 2025-2026 are included for every station
    for zid in needed:
        needed[zid].update({2025, 2026})
    return {zid: sorted(yrs) for zid, yrs in needed.items()}


def fetch_chunk_with_retry(client: AEMETClient, idema: str, s_iso: str, e_iso: str):
    for attempt in range(3):
        try:
            return client.get_station_daily(idema, s_iso, e_iso)
        except Exception as exc:
            msg = str(exc)
            if "429" in msg or "limite" in msg.lower():
                wait_s = 12 * (attempt + 1)
                print(f"    [429 rate-limit] esperando {wait_s}s...")
                time.sleep(wait_s)
                continue
            if "404" in msg or "No hay datos" in msg:
                return []
            if attempt < 2:
                time.sleep(3)
                continue
            print(f"    [{idema}] {s_iso}..{e_iso} aviso: {msg[:120]}")
            return []
    return []


def fetch_station_years(client: AEMETClient, idema: str, years: list) -> dict:
    out_dir = DATA_DIR / "weather_cache" / "aemet_historical"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"aemet_hist_{idema}_2010_2026.json"

    records = {}
    if out_file.exists():
        try:
            records = json.loads(out_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            records = {}

    today_iso = date.today().isoformat()
    for yr in years:
        # Check if we already have >= 330 days for this year
        existing_yr = sum(1 for d in records if d.startswith(f"{yr}-"))
        if existing_yr >= 330 and yr < 2026:
            print(f"  [{idema}] {yr}: ya cacheado ({existing_yr} días)")
            continue

        # Strictly <= 4 months per request (well within AEMET OpenData 6-month limit)
        chunks = [
            (f"{yr}-01-01", min(f"{yr}-04-30", today_iso)),
            (f"{yr}-05-01", min(f"{yr}-08-31", today_iso)),
            (f"{yr}-09-01", min(f"{yr}-12-31", today_iso)),
        ]
        added_yr = 0
        for s_iso, e_iso in chunks:
            if s_iso > e_iso:
                continue
            raw = fetch_chunk_with_retry(client, idema, s_iso, e_iso)
            for rec in raw:
                d_str = rec.get("fecha")
                if not d_str:
                    continue
                entry = {}
                prec = parse_aemet_float(rec.get("prec"))
                tmed = parse_aemet_float(rec.get("tmed"))
                tmin = parse_aemet_float(rec.get("tmin"))
                tmax = parse_aemet_float(rec.get("tmax"))
                vel = parse_aemet_float(rec.get("velmedia"))
                if prec is not None:
                    entry["precip_mm"] = prec
                if tmed is not None:
                    entry["temp_2m_c"] = tmed
                if tmin is not None:
                    entry["tmin_c"] = tmin
                if tmax is not None:
                    entry["tmax_c"] = tmax
                if vel is not None:
                    entry["wind_kmh"] = round(vel * 3.6, 2)
                if entry:
                    records[d_str] = entry
                    added_yr += 1
            time.sleep(0.95)
        print(f"  [{idema}] {yr}: +{added_yr} días")

        # Incremental atomic save after each year
        if records:
            tmp = out_file.with_suffix(f".tmp.{os.getpid()}")
            tmp.write_text(json.dumps(records, sort_keys=True), encoding="utf-8")
            os.replace(tmp, out_file)

    print(f"[{idema}] Total guardado: {len(records)} días ({min(records) if records else '-'} .. {max(records) if records else '-'})")
    return records


def main():
    client = AEMETClient(timeout=25.0)
    if not client.is_configured:
        raise SystemExit("AEMET_API_KEY no configurada o caducada.")

    zones = load_zones_config()
    needed = collect_needed_station_years()
    for zid, zcfg in zones.items():
        st = zcfg.ref_station
        yrs = needed.get(zid, [])
        print(f"\n=== {zid} ({st['name']} · idema={st['idema']} · {st['elev_m']} m) | años={yrs} ===")
        fetch_station_years(client, st["idema"], yrs)


if __name__ == "__main__":
    main()

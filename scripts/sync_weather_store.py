#!/usr/bin/env python3
"""Incrementally sync real past weather & 16-day forecasts for all active zones into SQLite.

Run daily (e.g. via cron or manually) so past observed days are stored permanently in
`data/weather_history.db` and Boletaria Studio remains resilient even if external APIs
are temporarily unreachable.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.config import load_zones_config
from boletus_madrid.weather.aemet import AEMETClient, fetch_aemet_daily_summary, fetch_aemet_forecast_7d, fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import apply_orographic_forecast_calibration, fetch_open_meteo_series
from boletus_madrid.weather.store import WeatherHistoryStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync persistent local weather history store for all Boletaria zones.")
    parser.add_argument("--lookback", type=int, default=35, help="Past days to ensure stored (default: 35).")
    parser.add_argument("--forecast-days", type=int, default=14, help="Forward forecast days to store (default: 14).")
    parser.add_argument("--zones", type=str, default="", help="Comma-separated zone IDs (default: all configured zones).")
    parser.add_argument("--force-full", action="store_true", help="Force full lookback refresh (e.g., to backfill AEMET or temp_min_c).")
    parser.add_argument("--stats-only", action="store_true", help="Print current store stats without calling external APIs.")
    args = parser.parse_args()

    store = WeatherHistoryStore()
    if args.stats_only:
        print(json.dumps(store.get_stats(), indent=2, ensure_ascii=False))
        return

    zones_cfg = load_zones_config()
    selected = [z.strip() for z in args.zones.split(",") if z.strip()] or list(zones_cfg.keys())
    today_dt = date.today()
    today_iso = today_dt.isoformat()
    yest_iso = (today_dt - timedelta(days=1)).isoformat()
    start_iso = (today_dt - timedelta(days=max(7, args.lookback))).isoformat()
    aemet_enabled = AEMETClient().is_configured

    def _needs_backfill(zid: str) -> bool:
        try:
            with sqlite3.connect(str(store.db_path)) as conn:
                row = conn.execute(
                    """
                    SELECT
                        SUM(CASE WHEN temp_min_c IS NULL THEN 1 ELSE 0 END),
                        SUM(CASE WHEN LOWER(source) LIKE '%aemet%' THEN 1 ELSE 0 END),
                        COUNT(*)
                    FROM daily_weather
                    WHERE zone_id = ? AND date >= ? AND date <= ? AND is_observed = 1
                    """,
                    (zid, start_iso, yest_iso),
                ).fetchone()
                if not row or (row[2] or 0) == 0:
                    return True
                missing_tmin = (row[0] or 0) > 0
                missing_aemet = aemet_enabled and (row[1] or 0) == 0
                return missing_tmin or missing_aemet
        except Exception:
            return False

    print(f"Syncing {len(selected)} zones -> {store.db_path} (today={today_iso}, AEMET={aemet_enabled})")
    ok_count = 0
    for idx, zid in enumerate(selected):
        zcfg = zones_cfg.get(zid)
        if not zcfg:
            print(f"  [SKIP] Unknown zone_id: {zid}")
            continue
        lat_c = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
        lon_c = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)

        missing_span = store.get_missing_observed_span(zid, start_iso, yest_iso)
        needs_full = args.force_full or (missing_span is not None) or _needs_backfill(zid)
        req_lookback = max(7, args.lookback) if needs_full else 4
        try:
            series = fetch_open_meteo_series(
                lat_c,
                lon_c,
                today_iso,
                lookback_days=req_lookback,
                forecast_days=max(0, args.forecast_days),
            )
            series = apply_orographic_forecast_calibration(
                series, zone_id=zid, today_iso=today_iso
            )
            ref_station = getattr(zcfg, "ref_station", None)
            aemet_days = 0
            if ref_station and aemet_enabled:
                aemet_merged = dict(
                    fetch_aemet_daily_summary(
                        ref_station["idema"],
                        today_iso,
                        lookback_days=req_lookback,
                    )
                )
                ine_code = ref_station.get("ine_code")
                if args.forecast_days > 0 and ine_code:
                    for d_fc, rec_fc in fetch_aemet_forecast_7d(ine_code).items():
                        if d_fc not in aemet_merged:
                            aemet_merged[d_fc] = rec_fc
                aemet_days = len(aemet_merged)
                series = fuse_aemet_with_open_meteo(
                    series, aemet_merged, station_elev_m=float(ref_station.get("elev_m", 1159.0))
                )
            n_up = store.upsert_series(zid, series, today_iso=today_iso)
            ok_count += 1
            print(
                f"  [OK] {zid:20s} upserted={n_up:2d}d "
                f"(lookback={req_lookback}d, aemet_days={aemet_days:2d}, source={series.source})"
            )
        except Exception as exc:
            print(f"  [ERR] {zid:20s} -> {exc}")
        if aemet_enabled and idx < len(selected) - 1:
            time.sleep(1.2)

    print(f"\nSynced {ok_count}/{len(selected)} zones.")
    print(json.dumps(store.get_stats(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

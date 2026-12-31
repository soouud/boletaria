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

from boletus_madrid.config import load_species_profiles, load_zones_config
from boletus_madrid.weather.aemet import AEMETClient, fetch_zone_station_days, fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import apply_orographic_forecast_calibration, fetch_open_meteo_series
from boletus_madrid.weather.store import WeatherHistoryStore, current_calendar_model_version


def _default_species_list() -> list[str]:
    return list(load_species_profiles().keys())


def _check_backfill(
    store: WeatherHistoryStore,
    zid: str,
    start_iso: str,
    yest_iso: str,
    aemet_enabled: bool,
    shadow_start_iso: str = "",
) -> tuple[bool, bool]:
    """Return `(needs_short_backfill, needs_shadow_tmin_backfill)` for one zone.

    Checks `temp_min_c IS NULL` across the full 90-day shadow window (`shadow_start_iso`) when enabled,
    so an older observed row with `temp_min_c = NULL` in days -90..-36 triggers a 90-day backfill
    instead of silently disabling `when_blend` (`engine._when_level` requires non-null `temp_min_c`).
    """
    check_start = min(start_iso, shadow_start_iso) if shadow_start_iso else start_iso
    try:
        rows = store.load_rows(zid, check_start, yest_iso)
    except Exception:
        return False, False
    short_obs = [r for d, r in rows.items() if d >= start_iso and int(r.get("is_observed", 0)) == 1]
    if not short_obs:
        needs_short = True
    else:
        missing_tmin_short = any(r.get("temp_min_c") is None for r in short_obs)
        missing_aemet = aemet_enabled and not any("aemet" in str(r.get("source", "")).lower() for r in short_obs)
        needs_short = missing_tmin_short or missing_aemet
    shadow_obs = (
        [r for d, r in rows.items() if d >= shadow_start_iso and int(r.get("is_observed", 0)) == 1]
        if shadow_start_iso
        else []
    )
    missing_tmin_shadow = any(r.get("temp_min_c") is None for r in shadow_obs)
    aemet_shadow_count = sum(1 for r in shadow_obs if "aemet" in str(r.get("source", "")).lower())
    missing_aemet_shadow = (
        aemet_enabled
        and bool(shadow_obs)
        and aemet_shadow_count < max(1, int(0.5 * len(shadow_obs)))
    )
    return needs_short, (missing_tmin_shadow or missing_aemet_shadow)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync persistent local weather history store for all Boletaria zones.")
    parser.add_argument("--lookback", type=int, default=35, help="Past days to ensure stored (default: 35).")
    parser.add_argument("--forecast-days", type=int, default=14, help="Forward forecast days to store (default: 14).")
    parser.add_argument("--zones", type=str, default="", help="Comma-separated zone IDs (default: all configured zones).")
    parser.add_argument("--force-full", action="store_true", help="Force full lookback refresh (e.g., to backfill AEMET or temp_min_c).")
    parser.add_argument("--stats-only", action="store_true", help="Print current store stats without calling external APIs.")
    parser.add_argument("--skip-calendar", action="store_true", help="Skip pre-recording daily calendar_forecast_history snapshots.")
    parser.add_argument("--calendar-only", action="store_true", help="Only pre-record today's calendar_forecast_history from stored weather (no API calls).")
    parser.add_argument(
        "--species",
        type=str,
        default="",
        help="Comma-separated species for calendar snapshots (default: all configured species in species_profiles.yaml).",
    )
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
    shadow_lookback = 0
    try:
        from boletus_madrid.model import shadow as _shadow_mod

        if _shadow_mod.load_model() is not None:
            shadow_lookback = int(_shadow_mod.HISTORY_DAYS)
    except Exception:
        shadow_lookback = 0
    shadow_start_iso = (
        (today_dt - timedelta(days=shadow_lookback)).isoformat() if shadow_lookback > 0 else start_iso
    )

    target_desc = "supabase" if store.backend == "supabase" else str(store.db_path)
    print(f"Syncing {len(selected)} zones -> {store.backend} ({target_desc}) (today={today_iso}, AEMET={aemet_enabled})")
    ok_zones = []
    consecutive_aemet_zero = 0
    aemet_circuit_open = False
    if args.calendar_only:
        ok_zones = [z for z in selected if z in zones_cfg]
    else:
        for idx, zid in enumerate(selected):
            zcfg = zones_cfg.get(zid)
            if not zcfg:
                print(f"  [SKIP] Unknown zone_id: {zid}")
                continue
            lat_c = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
            lon_c = 0.5 * (zcfg.bbox_wgs84.min_lon + zcfg.bbox_wgs84.max_lon)

            missing_span = store.get_missing_observed_span(zid, start_iso, yest_iso)
            needs_short_backfill, missing_tmin_shadow = _check_backfill(
                store,
                zid,
                start_iso,
                yest_iso,
                aemet_enabled and not aemet_circuit_open,
                shadow_start_iso=shadow_start_iso if shadow_lookback > 0 else "",
            )
            needs_shadow_backfill = shadow_lookback > 0 and (
                missing_tmin_shadow
                or store.get_missing_observed_span(zid, shadow_start_iso, yest_iso) is not None
            )
            needs_full = args.force_full or (missing_span is not None) or needs_shadow_backfill or needs_short_backfill
            # Validated AEMET climatology lands ~4 days late: re-read enough days for it to replace provisional ones.
            # If the frozen shadow model is present and 90-day history is incomplete, backfill 90d once so
            # shadow_predictions populates automatically on Cloud Run daily sync without manual flags.
            req_lookback = max(7, args.lookback, shadow_lookback if needs_shadow_backfill else 0) if needs_full else 10
            try:
                series = fetch_open_meteo_series(
                    lat_c,
                    lon_c,
                    today_iso,
                    lookback_days=req_lookback,
                    forecast_days=max(0, args.forecast_days),
                )
                stored_past = None if needs_full else store.load_series(zid, start_iso, yest_iso, require_all_observed=True)
                if stored_past is not None:
                    series = store.merge_series(stored_past, series, source_label=series.source)
                ref_station = getattr(zcfg, "ref_station", None)
                aemet_days = 0
                if ref_station and aemet_enabled and not aemet_circuit_open:
                    # Anchor strictly observed past days to official AEMET mountain station measurements;
                    # future (+1..+14d) stays governed by the validated Motor Boletaria ensemble + orographic calibration.
                    # Two at a time and a pause between zones: AEMET limits requests per minute.
                    aemet_obs = fetch_zone_station_days(
                        zcfg, today_iso, max_workers=2, lookback_days=req_lookback
                    )
                    aemet_days = len(aemet_obs)
                    if aemet_days > 0:
                        consecutive_aemet_zero = 0
                    else:
                        consecutive_aemet_zero += 1
                        if consecutive_aemet_zero >= 2:
                            aemet_circuit_open = True
                            print(
                                "  [WARN] AEMET sin respuesta en 2 comarcas seguidas: "
                                "circuit breaker abierto para completar el resto con Open-Meteo+AIFS+oro."
                            )
                    series = fuse_aemet_with_open_meteo(
                        series, aemet_obs, station_elev_m=float(ref_station.get("elev_m", 1159.0))
                    )
                series = apply_orographic_forecast_calibration(
                    series, zone_id=zid, today_iso=today_iso
                )
                n_up = store.upsert_series(zid, series, today_iso=today_iso)
                ok_zones.append(zid)
                print(
                    f"  [OK] {zid:20s} upserted={n_up:2d}d "
                    f"(lookback={req_lookback}d, aemet_days={aemet_days:2d}, source={series.source})"
                )
            except Exception as exc:
                print(f"  [ERR] {zid:20s} -> {exc}")
            if aemet_enabled and not aemet_circuit_open and idx < len(selected) - 1:
                time.sleep(6.0)

        print(f"\nSynced {len(ok_zones)}/{len(selected)} zones.")

    if ok_zones and not args.skip_calendar:
        species_list = [s.strip() for s in args.species.split(",") if s.strip()] or _default_species_list()
        _prerecord_calendar_snapshots(
            store=store,
            zone_ids=ok_zones,
            species_list=species_list,
            today_dt=today_dt,
        )

    if ok_zones:
        _record_shadow_model(store, ok_zones, today_dt)
        _record_blind_morel(store, ok_zones, today_dt)

    print(json.dumps(store.get_stats(), indent=2, ensure_ascii=False))


def _record_shadow_model(store: WeatherHistoryStore, zone_ids: list[str], today_dt: date) -> None:
    """Log the frozen parallel model (+0..+10d). Internal only; a failure here must never break the sync."""
    from boletus_madrid.model import shadow

    if shadow.load_model() is None:
        print("[shadow] No hay modelo congelado válido: no se registra nada.")
        return
    start = (today_dt - timedelta(days=shadow.HISTORY_DAYS)).isoformat()
    targets = [(today_dt + timedelta(days=k)).isoformat() for k in range(11)]
    total, short = 0, []
    for zid in zone_ids:
        try:
            # Load up to the furthest available forecast day (+10d down to +0d) so missing +10d never drops +0..+9d
            series = None
            for end_iso in reversed(targets):
                series = store.load_series(zid, start, end_iso)
                if series is not None:
                    break
            pred = shadow.predict_zone(zid, series, targets) if series is not None else {}
            total += store.upsert_shadow_predictions(shadow.MODEL_ID, zid, today_dt.isoformat(), pred)
            if not pred:
                short.append(zid)
        except Exception as exc:
            print(f"[shadow] {zid}: {exc}")
    print(f"[shadow] {shadow.MODEL_ID}: {total} predicciones registradas (no se muestran).")
    if short:
        print(f"[shadow] Sin {shadow.HISTORY_DAYS} días guardados en {', '.join(short)}: usa --force-full --lookback 90 una vez.")


def _record_blind_morel(store: WeatherHistoryStore, zone_ids: list[str], today_dt: date) -> None:
    """Log the frozen morel rule in spring (+0..+10d). Internal only; a failure here must never break the sync."""
    from boletus_madrid.model import blind_morel as bm

    targets = [d for d in (today_dt + timedelta(days=k) for k in range(11)) if bm.in_season(d)]
    if not targets:
        return
    rule = bm.load_rule()
    if rule is None:
        print("[colmenillas] No hay regla congelada válida: no se registra nada.")
        return
    start = (today_dt - timedelta(days=bm.RAIN_DAYS - 1)).isoformat()
    total, short = 0, []
    for zid in [z for z in zone_ids if z in rule["zones"]]:
        try:
            series = next((s for d in reversed(targets) if (s := store.load_series(zid, start, d.isoformat())) is not None), None)
            pred = bm.predict_zone(zid, series, [d.isoformat() for d in targets])
            total += store.upsert_shadow_predictions(bm.MODEL_ID, zid, today_dt.isoformat(), pred)
            if not pred:
                short.append(zid)
        except Exception as exc:
            print(f"[colmenillas] {zid}: {exc}")
    print(f"[colmenillas] {bm.MODEL_ID}: {total} notas registradas (no se muestran).")
    if short:
        print(f"[colmenillas] Faltan días de tiempo en {', '.join(short)}.")


def _prerecord_calendar_snapshots(
    store: WeatherHistoryStore,
    zone_ids: list[str],
    species_list: list[str],
    today_dt: date,
) -> None:
    """Pre-record daily +0..+10d calendar_forecast_history for all synced zones & species
    so every comarca accumulates continuous day-by-day forecast drift even without visits."""
    import numpy as np
    from boletus_madrid.config import DATA_DIR, load_zones_config
    from boletus_madrid.model import when_blend
    from boletus_madrid.model.engine import BoletusEngine, _thermal_cliff_uncertainty
    from boletus_madrid.weather.open_meteo import load_ai_ensemble_divergence

    zones_cfg = load_zones_config()
    today_iso = today_dt.isoformat()
    target_dates = [(today_dt + timedelta(days=k)).isoformat() for k in range(11)]
    print(f"\nPre-recording calendar snapshots for {len(zone_ids)} zones x {len(species_list)} species (issued={today_iso})...")

    total_rows = 0
    for zid in zone_ids:
        try:
            zcfg = zones_cfg[zid]
            zeng = BoletusEngine(pilot_dir=DATA_DIR / "zones" / zid, cfg=zcfg)
            bb = zeng.cfg.bbox_wgs84
            lat_c = 0.5 * (bb.min_lat + bb.max_lat)
            lon_c = 0.5 * (bb.min_lon + bb.max_lon)
            div_map = load_ai_ensemble_divergence(lat=lat_c, lon=lon_c, dates=target_dates)
            for sp_name in species_list:
                rows_to_save, blend_rows = [], []
                for offset, d_iso in enumerate(target_dates):
                    ev = zeng.evaluate(
                        species=sp_name,
                        target_date=d_iso,
                        scenario="autumn_bloom",
                        use_live_weather=True,
                        base_date=today_iso,
                    )
                    suit = ev["final_suitability"]
                    if "when_factor" in ev:  # so that the formula alone can still be recovered and examined later
                        blend_rows.append({"date": d_iso, "score": round(float(ev["when_factor"].flat[0]), 4),
                                           "better_than_pct": round(float(ev["months_score"].flat[0]) * 100.0, 1)})
                    lm = zeng.legal_grid(d_iso) != 0
                    if np.any(lm):
                        pct = round(float(np.max(np.where(lm, suit, -1.0))) * 100.0, 1)
                    else:
                        pct = 0.0
                    pct = max(0.0, pct)
                    if offset == 0:
                        unc_pct, conf_lvl = 0.0, "alta"
                    else:
                        dv = div_map.get(d_iso)
                        if dv is not None:
                            st_val = float(np.mean(ev["soil_temp_c"]))
                            tm_val = float(np.percentile(ev["air_temp_min_c"], 15))
                            sp_val, conf_lvl, _ = _thermal_cliff_uncertainty(
                                base_spread_pct=float(dv["spread_pct"]),
                                conf_level=str(dv["confidence_level"]),
                                conf_label=str(dv["confidence_label"]),
                                soil_temp_c=st_val,
                                temp_min_c=tm_val,
                                species=sp_name,
                                day_offset=offset,
                                primary_pct=pct,
                            )
                            unc_pct = round(sp_val, 1)
                        else:
                            unc_pct, conf_lvl = None, None
                    rows_to_save.append({
                        "target_date": d_iso,
                        "suitability_pct": pct,
                        "uncertainty_pct": unc_pct,
                        "confidence_level": conf_lvl,
                    })
                total_rows += store.upsert_calendar_forecasts(
                    zone_id=zid,
                    species=sp_name,
                    issued_date=today_iso,
                    rows=rows_to_save,
                    model_version=current_calendar_model_version(),
                )
                if blend_rows:
                    store.upsert_shadow_predictions(when_blend.TABLES_ID, zid, today_iso, {sp_name: blend_rows})
            print(f"  [CAL] {zid:20s} -> {len(species_list) * len(target_dates)} rows saved")
        except Exception as exc:
            print(f"  [CAL ERR] {zid:20s} -> {exc}")
    print(f"Calendar snapshot sync complete: {total_rows} rows upserted.")


if __name__ == "__main__":
    main()

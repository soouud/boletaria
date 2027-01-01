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

from boletus_madrid.config import load_species_profiles, load_zones_config, use_madrid_time
from boletus_madrid.weather.aemet import AEMETClient, fetch_zone_station_days, fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import apply_orographic_forecast_calibration, fetch_open_meteo_series
from boletus_madrid.weather.store import WeatherHistoryStore, current_calendar_model_version, is_settled


def _default_species_list() -> list[str]:
    return list(load_species_profiles().keys())


RECENT_DAYS = 10  # re-read on every run: validated AEMET climatology lands ~4 days late


def _needs_full(store: WeatherHistoryStore, zid: str, today: date, depth: int, aemet_enabled: bool) -> bool:
    """Whether some day the short run no longer reaches is missing, incomplete or was never asked to the stations."""

    def iso(days_ago: int) -> str:
        return (today - timedelta(days=days_ago)).isoformat()

    rows = store.load_rows(zid, iso(depth), iso(RECENT_DAYS + 1))
    for k in range(RECENT_DAYS + 1, depth + 1):
        row = rows.get(iso(k))
        if row is None or int(row.get("is_observed", 0)) != 1 or row.get("temp_min_c") is None:
            return True
        if aemet_enabled and not is_settled(row.get("source")):
            return True
    return False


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
    use_madrid_time()

    store = WeatherHistoryStore()
    if args.stats_only:
        print(json.dumps(store.get_stats(), indent=2, ensure_ascii=False))
        return

    zones_cfg = load_zones_config()
    selected = [z.strip() for z in args.zones.split(",") if z.strip()] or list(zones_cfg.keys())
    today_dt = date.today()
    today_iso = today_dt.isoformat()
    yest_iso = (today_dt - timedelta(days=1)).isoformat()
    four_ago_iso = (today_dt - timedelta(days=4)).isoformat()
    start_iso = (today_dt - timedelta(days=max(7, args.lookback))).isoformat()
    aemet_enabled = AEMETClient().is_configured
    shadow_lookback = 0
    try:
        from boletus_madrid.model import shadow as _shadow_mod

        if _shadow_mod.load_model() is not None:
            shadow_lookback = int(_shadow_mod.HISTORY_DAYS)
    except Exception:
        shadow_lookback = 0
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

            use_aemet = aemet_enabled and not aemet_circuit_open
            # The frozen model needs 90 days: a new zone, or one whose stations failed, fills them by itself
            depth = max(RECENT_DAYS, args.lookback, shadow_lookback)
            try:
                needs_full = args.force_full or _needs_full(store, zid, today_dt, depth, use_aemet)
                req_lookback = depth if needs_full else RECENT_DAYS
                series = fetch_open_meteo_series(
                    lat_c,
                    lon_c,
                    today_iso,
                    lookback_days=req_lookback,
                    forecast_days=max(0, args.forecast_days),
                )
                recent_iso = (today_dt - timedelta(days=RECENT_DAYS)).isoformat()
                stored_past = None if needs_full else store.load_series(zid, start_iso, recent_iso, require_all_observed=True)
                if stored_past is not None:
                    series = store.merge_series(stored_past, series, source_label=series.source)
                ref_station = getattr(zcfg, "ref_station", None)
                aemet_obs: dict = {}
                if ref_station and use_aemet:
                    # Anchor strictly observed past days to official AEMET mountain station measurements;
                    # future (+1..+14d) stays governed by the validated Motor Boletaria ensemble + orographic calibration.
                    # Two at a time and a pause between zones: AEMET limits requests per minute.
                    aemet_obs = fetch_zone_station_days(
                        zcfg, today_iso, max_workers=2, lookback_days=req_lookback
                    )
                    if aemet_obs:
                        consecutive_aemet_zero = 0
                    else:
                        consecutive_aemet_zero += 1
                        if consecutive_aemet_zero >= 2:
                            aemet_circuit_open = True
                            print(
                                "  [WARN] AEMET sin respuesta en 2 comarcas seguidas: "
                                "circuit breaker abierto para completar el resto con Open-Meteo+AIFS+oro."
                            )
                if ref_station:
                    ref_elev = float(ref_station.get("elev_m", 1159.0))
                    measured = store.with_measured_days(zid, aemet_obs, series.dates[0], yest_iso, ref_elev)
                    series = fuse_aemet_with_open_meteo(series, measured, station_elev_m=ref_elev)
                series = apply_orographic_forecast_calibration(
                    series, zone_id=zid, today_iso=today_iso
                )
                # If the daily climatology answered, the settled days it does not bring will not come later either
                asked = recent_iso if sum(1 for d in aemet_obs if d < recent_iso) >= 3 else None
                n_up = store.upsert_series(zid, series, today_iso=today_iso, asked_before=asked)
                ok_zones.append(zid)
                last4 = sum(1 for d, s in zip(series.dates, series.station_share) if s > 0 and d >= four_ago_iso) if ref_station else 0
                print(
                    f"  [OK] {zid:20s} upserted={n_up:2d}d (lookback={req_lookback}d, aemet_days={len(aemet_obs):2d}, "
                    f"medidos_ultimos_4_dias={last4}, source={series.source})"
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
        _record_saih_pluviometers(store, today_dt)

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


def _record_saih_pluviometers(store: WeatherHistoryStore, today_dt: date) -> None:
    """Record live SAIH Duero mountain rain-gauge snapshot in shadow mode (never alters daily_weather)."""
    from boletus_madrid.weather.saih import record_saih_daily_shadow

    try:
        res = record_saih_daily_shadow(store, today_dt.isoformat())
        if res.get("ok"):
            print(
                f"[saih-duero] {res['gauges_read']}/{res['gauges_configured']} pluviómetros leídos "
                f"({res['zones_covered']} comarcas, deltas_24h={res['deltas_computed']}, "
                f"supabase={res['persisted_supabase']})."
            )
        else:
            print(f"[saih-duero] Sin captura hoy ({res.get('reason', 'unknown')}).")
    except Exception as exc:
        print(f"[saih-duero] Aviso no bloqueante: {exc}")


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
                rows_to_save, blend_rows, formula_rows = [], [], []
                for offset, d_iso in enumerate(target_dates):
                    ev = zeng.evaluate(
                        species=sp_name,
                        target_date=d_iso,
                        scenario="autumn_bloom",
                        use_live_weather=True,
                        base_date=today_iso,
                    )
                    suit = ev["final_suitability"]
                    lm = zeng.legal_grid(d_iso, weekly=False) != 0  # as in the calendar: a closed Monday keeps its score

                    def best_pct(scores: np.ndarray) -> float:
                        return max(0.0, round(float(np.max(np.where(lm, scores, -1.0))) * 100.0, 1)) if np.any(lm) else 0.0

                    pct = best_pct(suit)
                    if "when_factor" in ev:  # each half on its own, to examine them later without unpicking the blend
                        blend_rows.append({"date": d_iso, "score": round(float(ev["when_factor"].flat[0]), 4),
                                           "better_than_pct": round(float(ev["months_score"].flat[0]) * 100.0, 1)})
                        alone = zeng.formula_alone(sp_name, d_iso, today_iso)["final_suitability"]
                        formula_rows.append({"date": d_iso, "score": best_pct(alone), "better_than_pct": round(float(np.mean(alone)) * 100.0, 1)})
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
                    store.upsert_shadow_predictions(when_blend.FORMULA_ID, zid, today_iso, {sp_name: formula_rows})
            print(f"  [CAL] {zid:20s} -> {len(species_list) * len(target_dates)} rows saved")
        except Exception as exc:
            print(f"  [CAL ERR] {zid:20s} -> {exc}")
    print(f"Calendar snapshot sync complete: {total_rows} rows upserted.")


if __name__ == "__main__":
    main()

"""Regression tests protecting measured AEMET days against partial AEMET responses.

If AEMET returns only a subset of dates (e.g., hourly observations for yesterday while the
climatology endpoint is down), unmatched model dates must:
1. Never overwrite previously persisted AEMET-measured rows (in SQLite or Supabase).
2. Never be mislabeled with `aemet+...` in `daily_weather.source`.
"""

from __future__ import annotations

from datetime import date, timedelta
import importlib.util
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from boletus_madrid.weather.aemet import fuse_aemet_with_open_meteo
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, apply_orographic_forecast_calibration
from boletus_madrid.weather.store import WeatherHistoryStore

ROOT = Path(__file__).resolve().parents[1]


def _make_series(days: List[str], precip: float, temp: float, source: str = "open-meteo-live", elev: float = 1200.0):
    n = len(days)
    return DailyWeatherSeries(
        dates=list(days),
        precip_mm=np.full(n, precip, dtype=np.float64),
        temp_2m_c=np.full(n, temp, dtype=np.float64),
        soil_temp_c=np.full(n, temp - 1.0, dtype=np.float64),
        soil_moisture=np.full(n, 0.25, dtype=np.float64),
        wind_kmh=np.full(n, 8.0, dtype=np.float64),
        et0_mm=np.full(n, 1.5, dtype=np.float64),
        ref_elevation_m=elev,
        source=source,
        temp_min_c=np.full(n, temp - 4.0, dtype=np.float64),
    )


def test_partial_aemet_never_overwrites_or_mislabels_measured_days_sqlite(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w.db")
    today = date(2026, 12, 31)
    days = [(today - timedelta(days=10 - i)).isoformat() for i in range(11)]  # 10 observed + today

    # 1. Initial complete AEMET measurement on all 10 observed days (precip=22.0)
    full_aemet = {d: {"precip_mm": 22.0, "temp_2m_c": 9.5, "temp_min_c": 4.0, "wind_kmh": 6.0} for d in days[:-1]}
    fused_full = fuse_aemet_with_open_meteo(_make_series(days, precip=1.0, temp=12.0), full_aemet, station_elev_m=1400.0)
    assert fused_full.aemet_dates == frozenset(days[:-1])
    store.upsert_series("cantalojas_galve", fused_full, today_iso=today.isoformat())

    # 2. Partial AEMET response: only days 8..9 arrive; days 0..7 are missing (Open-Meteo precip=1.0)
    partial_aemet = {
        days[8]: {"precip_mm": 15.0, "temp_2m_c": 8.0, "temp_min_c": 2.0},
        days[9]: {"precip_mm": 18.0, "temp_2m_c": 7.5, "temp_min_c": 1.5},
    }
    fused_partial = fuse_aemet_with_open_meteo(
        _make_series(days, precip=1.0, temp=12.0), partial_aemet, station_elev_m=1400.0
    )
    fused_partial = apply_orographic_forecast_calibration(fused_partial, zone_id="cantalojas_galve", today_iso=today.isoformat())
    assert fused_partial.aemet_dates == frozenset([days[8], days[9]])
    store.upsert_series("cantalojas_galve", fused_partial, today_iso=today.isoformat())

    rows = store.load_rows("cantalojas_galve", days[0], days[-1])
    for d in days[:8]:
        assert abs(rows[d]["precip_mm"] - 22.0) < 1e-6, f"Measured AEMET day {d} was overwritten!"
        assert "aemet" in rows[d]["source"].lower()
    assert abs(rows[days[8]]["precip_mm"] - 15.0) < 1e-6
    assert abs(rows[days[9]]["precip_mm"] - 18.0) < 1e-6
    assert "aemet" in rows[days[8]]["source"].lower()
    assert "aemet" in rows[days[9]]["source"].lower()


def test_partial_aemet_on_new_zone_only_labels_measured_days_as_aemet(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w_new.db")
    today = date(2026, 12, 31)
    days = [(today - timedelta(days=10 - i)).isoformat() for i in range(11)]

    # Empty store: AEMET only returns days 8..9
    partial_aemet = {
        days[8]: {"precip_mm": 12.0, "temp_2m_c": 8.0, "temp_min_c": 2.0},
        days[9]: {"precip_mm": 14.0, "temp_2m_c": 7.0, "temp_min_c": 1.0},
    }
    fused = fuse_aemet_with_open_meteo(_make_series(days, precip=3.0, temp=11.0), partial_aemet, station_elev_m=1400.0)
    store.upsert_series("burgos_pinares", fused, today_iso=today.isoformat())

    rows = store.load_rows("burgos_pinares", days[0], days[-1])
    for d in days[:8]:
        assert "aemet" not in rows[d]["source"].lower(), f"Unmatched day {d} mislabeled as {rows[d]['source']}"
        assert abs(rows[d]["precip_mm"] - 3.0) < 1e-6
    for d in (days[8], days[9]):
        assert "aemet" in rows[d]["source"].lower()


def test_merge_series_clears_aemet_on_overlapped_fresh_days_until_fused(tmp_path):
    store = WeatherHistoryStore(tmp_path / "w_merge.db")
    today = date(2026, 12, 31)
    days = [(today - timedelta(days=10 - i)).isoformat() for i in range(11)]

    # Seed days 0..9 with real AEMET measurements (precip=25.0)
    full_aemet = {d: {"precip_mm": 25.0, "temp_2m_c": 9.0, "temp_min_c": 3.0} for d in days[:-1]}
    store.upsert_series(
        "guadarrama_lozoya",
        fuse_aemet_with_open_meteo(_make_series(days, precip=1.0, temp=11.0), full_aemet, station_elev_m=1400.0),
        today_iso=today.isoformat(),
    )

    # Incremental sync: stored_past (days 0..9, AEMET) merged with fresh Open-Meteo (days 7..10, precip=0.5)
    # and partial AEMET only matching day 9 (missing days 7..8).
    stored_past = store.load_series("guadarrama_lozoya", days[0], days[9], require_all_observed=True)
    fresh_om = _make_series(days[7:], precip=0.5, temp=11.0, source="open-meteo-live", elev=1200.0)
    merged = WeatherHistoryStore.merge_series(stored_past, fresh_om, source_label="open-meteo-live")
    assert days[6] in merged.aemet_dates
    assert days[7] not in merged.aemet_dates
    assert days[8] not in merged.aemet_dates

    fused = fuse_aemet_with_open_meteo(
        merged, {days[9]: {"precip_mm": 19.0, "temp_2m_c": 8.0, "temp_min_c": 2.0}}, station_elev_m=1400.0
    )
    store.upsert_series("guadarrama_lozoya", fused, today_iso=today.isoformat())

    rows = store.load_rows("guadarrama_lozoya", days[0], days[9])
    # Days 7 and 8 must NOT be overwritten by Open-Meteo's 0.5 mm!
    assert abs(rows[days[7]]["precip_mm"] - 25.0) < 1e-6
    assert abs(rows[days[8]]["precip_mm"] - 25.0) < 1e-6
    assert abs(rows[days[9]]["precip_mm"] - 19.0) < 1e-6


def test_partial_aemet_protection_on_supabase_rest_path(tmp_path):
    store = WeatherHistoryStore(tmp_path / "unused.db")
    today = date(2026, 12, 31)
    days = [(today - timedelta(days=5 - i)).isoformat() for i in range(6)]

    stored_pg: Dict[str, Dict[str, Any]] = {
        d: {
            "zone_id": "cantalojas_galve",
            "date_iso": d,
            "precip_mm": 30.0,
            "temp_2m_c": 9.0,
            "temp_min_c": 3.0,
            "soil_temp_c": 8.0,
            "soil_moisture": 0.30,
            "wind_kmh": 7.0,
            "et0_mm": 1.2,
            "ref_elevation_m": 1400.0,
            "source": "aemet+open-meteo-live",
            "is_observed": 1,
            "updated_at": "2026-12-30T06:00:00Z",
        }
        for d in days[:5]
    }
    written_batches: List[List[Dict[str, Any]]] = []

    class _FakeRest:
        def select_all(self, table, params):
            return list(stored_pg.values())

    store._rest = _FakeRest()
    store._pg_upsert = lambda table, rows, on_conflict: written_batches.append(list(rows)) if table == "daily_weather" else None

    # Partial AEMET only includes day 4; days 0..3 must be skipped and never overwritten
    fused_partial = fuse_aemet_with_open_meteo(
        _make_series(days, precip=2.0, temp=12.0),
        {days[4]: {"precip_mm": 11.0, "temp_2m_c": 8.0, "temp_min_c": 2.0}},
        station_elev_m=1400.0,
    )
    store.upsert_series("cantalojas_galve", fused_partial, today_iso=today.isoformat(), save_snapshot=False)

    assert len(written_batches) == 1
    upserted_by_date = {r["date_iso"]: r for r in written_batches[0]}
    for protected_day in days[:4]:
        assert protected_day not in upserted_by_date, f"Protected AEMET day {protected_day} was sent to Supabase upsert!"
    assert days[4] in upserted_by_date
    assert "aemet" in upserted_by_date[days[4]]["source"].lower()
    assert abs(upserted_by_date[days[4]]["precip_mm"] - 11.0) < 1e-6


def test_sync_backfill_triggers_90d_when_partial_aemet_coverage_is_low(tmp_path):
    from boletus_madrid.model import shadow

    spec = importlib.util.spec_from_file_location("sync_ws_part", ROOT / "scripts" / "sync_weather_store.py")
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)

    store = WeatherHistoryStore(tmp_path / "w_part.db")
    today_dt = date(2026, 12, 31)
    n = 95
    days = [(today_dt - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]
    # Only 5 days measured by AEMET out of 94 observed days -> must still trigger 90d backfill
    partial_aemet = {d: {"precip_mm": 10.0, "temp_2m_c": 9.0, "temp_min_c": 3.0} for d in days[-6:-1]}
    fused = fuse_aemet_with_open_meteo(_make_series(days, precip=2.0, temp=10.0), partial_aemet, station_elev_m=1400.0)
    store.upsert_series("cantalojas_galve", fused, today_iso=today_dt.isoformat())

    yest_iso = (today_dt - timedelta(days=1)).isoformat()
    start_iso = (today_dt - timedelta(days=35)).isoformat()
    shadow_start_iso = (today_dt - timedelta(days=shadow.HISTORY_DAYS)).isoformat()
    assert sync._check_backfill(store, "cantalojas_galve", start_iso, yest_iso, True, shadow_start_iso) == (False, True)

"""Persistent SQLite weather history & forecast snapshot store per study zone.

Eliminates redundant historical API downloads by storing immutable past observed days
(Open-Meteo / AEMET fused) locally, and provides graceful offline degradation when
external weather APIs are temporarily unreachable.
"""

from __future__ import annotations

from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from ..config import CONFIG_DIR, DATA_DIR
from ..storage.supabase_data import SupabaseRest, supabase_enabled
from .open_meteo import SOIL_MOISTURE_DAILY_MEMORY, SOIL_MOISTURE_PER_MM, DailyWeatherSeries


DEFAULT_WEATHER_DB = DATA_DIR / "weather_history.db"
_PG_UPSERT_CHUNK = 200
# Who measured each stored day, written in front of its `source`:
#   "aemet-day85+…"   stations holding 85 % of the zone's weight measured it
#   "sin-estacion+…"  the stations answered and have nothing for that settled day: no point in asking again
#   "aemet+…"         written before this existed: some day of that batch was measured, maybe not this one
#   anything else     weather model
_DAY_TAG, _NONE_TAG = "aemet-day", "sin-estacion+"
_READ_CACHE_TTL_S = 60.0
_READ_CACHE_MAX_ENTRIES = 128
_CALENDAR_MODEL_VERSION_CACHE: Optional[str] = None


def current_calendar_model_version(force_refresh: bool = False) -> str:
    """Return a deterministic short version tag (`v3-<8hex>`) for calendar forecast history.

    Derived from the raw bytes of `config/species_profiles.yaml`, `config/orographic_calibration.json`
    and the tables of the boletus blend, so any change to fruiting formulas, seasonal windows, frost
    calibration or blend automatically isolates its forecast-drift history from prior model eras.
    """
    global _CALENDAR_MODEL_VERSION_CACHE
    if _CALENDAR_MODEL_VERSION_CACHE is not None and not force_refresh:
        return _CALENDAR_MODEL_VERSION_CACHE
    h = hashlib.sha256()
    blend_tables = sorted((DATA_DIR / "models").glob("boletus_when_blend_*.json"))
    for p in (CONFIG_DIR / "species_profiles.yaml", CONFIG_DIR / "orographic_calibration.json", *blend_tables):
        h.update(p.name.encode("utf-8"))
        h.update(b"\x00")
        try:
            h.update(p.read_bytes())
        except OSError:
            h.update(b"missing")
        h.update(b"\x00")
    tag = f"v3-{h.hexdigest()[:8]}"
    _CALENDAR_MODEL_VERSION_CACHE = tag
    return tag


def station_share(source: Any) -> float:
    """Share of the zone's stations behind a stored day, from its `source` tag. 0 = weather model."""
    s = str(source or "")
    if not s.startswith(_DAY_TAG):
        return 0.0
    digits = s[len(_DAY_TAG):].split("+", 1)[0]
    return int(digits) / 100.0 if digits.isdigit() else 0.0


def is_settled(source: Any) -> bool:
    """Whether a past day needs no more station data: measured, or known not to have been."""
    return str(source or "").startswith((_DAY_TAG, _NONE_TAG))


def _source_rank(source: Any) -> float:
    s = str(source or "").lower()
    if s.startswith(_DAY_TAG):
        return 2.0 + station_share(s)
    return 1.0 if s.startswith(_NONE_TAG) or "aemet" in s else 0.0


def _is_missing_model_version_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "model_version" in msg and ("column" in msg or "schema cache" in msg or "42703" in msg or "pgrst204" in msg)


class WeatherHistoryStore:
    """Thread-safe persistent daily weather archive & forecast snapshot store.

    Uses Supabase Postgres (PostgREST via service role key) when `BOLETARIA_STORAGE_BACKEND=supabase`
    and no explicit `db_path` override was provided; otherwise uses local SQLite.
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        rest: Optional[SupabaseRest] = None,
        cache_ttl_seconds: float = _READ_CACHE_TTL_S,
    ):
        self._lock = threading.Lock()
        self._cache_ttl_s = max(0.0, float(cache_ttl_seconds))
        self._read_cache: "OrderedDict[Tuple[Any, ...], Tuple[float, Any]]" = OrderedDict()

        if rest is not None:
            self._rest: Optional[SupabaseRest] = rest
        elif db_path is None and supabase_enabled():
            self._rest = SupabaseRest(
                os.environ.get("SUPABASE_URL", ""),
                os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""),
            )
        else:
            self._rest = None

        self.backend = "supabase" if self._rest is not None else "sqlite"
        self.db_path = Path(db_path) if db_path else DEFAULT_WEATHER_DB
        if self._rest is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_schema()

    def _cache_get(self, key: Tuple[Any, ...]) -> Tuple[bool, Any]:
        if self._cache_ttl_s <= 0.0:
            return False, None
        with self._lock:
            entry = self._read_cache.get(key)
            if entry is None:
                return False, None
            ts, val = entry
            if (time.monotonic() - ts) > self._cache_ttl_s:
                self._read_cache.pop(key, None)
                return False, None
            self._read_cache.move_to_end(key)
            return True, val

    def _cache_set(self, key: Tuple[Any, ...], val: Any) -> None:
        if self._cache_ttl_s <= 0.0:
            return
        with self._lock:
            self._read_cache[key] = (time.monotonic(), val)
            self._read_cache.move_to_end(key)
            while len(self._read_cache) > _READ_CACHE_MAX_ENTRIES:
                self._read_cache.popitem(last=False)

    def _cache_invalidate(self, kind: str, zone_id: Optional[str] = None, species: Optional[str] = None) -> None:
        with self._lock:
            drop = [
                k for k in self._read_cache
                if k[0] == kind
                and (zone_id is None or (len(k) > 1 and k[1] == zone_id))
                and (species is None or (len(k) > 2 and k[2] == species))
            ]
            for k in drop:
                self._read_cache.pop(k, None)

    def _pg_upsert(self, table: str, rows: List[Dict[str, Any]], on_conflict: str) -> None:
        assert self._rest is not None
        for i in range(0, len(rows), _PG_UPSERT_CHUNK):
            chunk = rows[i : i + _PG_UPSERT_CHUNK]
            self._rest.request(
                "POST",
                table,
                params={"on_conflict": on_conflict},
                body=chunk,
                prefer="resolution=merge-duplicates,return=minimal",
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            with self._connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS daily_weather (
                        zone_id TEXT NOT NULL,
                        date TEXT NOT NULL,
                        precip_mm REAL NOT NULL,
                        temp_2m_c REAL NOT NULL,
                        soil_temp_c REAL NOT NULL,
                        soil_moisture REAL NOT NULL,
                        wind_kmh REAL NOT NULL,
                        et0_mm REAL NOT NULL,
                        ref_elevation_m REAL NOT NULL,
                        source TEXT NOT NULL,
                        is_observed INTEGER NOT NULL DEFAULT 0,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (zone_id, date)
                    );

                    CREATE INDEX IF NOT EXISTS idx_daily_weather_zone_obs
                        ON daily_weather (zone_id, is_observed, date);

                    CREATE TABLE IF NOT EXISTS forecast_snapshots (
                        zone_id TEXT NOT NULL,
                        issued_date TEXT NOT NULL,
                        target_date TEXT NOT NULL,
                        lead_days INTEGER NOT NULL,
                        precip_mm REAL NOT NULL,
                        temp_2m_c REAL NOT NULL,
                        soil_temp_c REAL NOT NULL,
                        soil_moisture REAL NOT NULL,
                        wind_kmh REAL NOT NULL,
                        et0_mm REAL NOT NULL,
                        ref_elevation_m REAL NOT NULL,
                        source TEXT NOT NULL,
                        PRIMARY KEY (zone_id, issued_date, target_date)
                    );

                    CREATE INDEX IF NOT EXISTS idx_fc_snap_zone_lead
                        ON forecast_snapshots (zone_id, lead_days, issued_date);

                    CREATE TABLE IF NOT EXISTS calendar_forecast_history (
                        zone_id TEXT NOT NULL,
                        species TEXT NOT NULL,
                        issued_date TEXT NOT NULL,
                        target_date TEXT NOT NULL,
                        suitability_pct REAL NOT NULL,
                        uncertainty_pct REAL,
                        confidence_level TEXT,
                        updated_at TEXT NOT NULL,
                        model_version TEXT NOT NULL DEFAULT 'legacy',
                        PRIMARY KEY (zone_id, species, issued_date, target_date)
                    );

                    CREATE INDEX IF NOT EXISTS idx_cal_fc_hist_lookup
                        ON calendar_forecast_history (zone_id, species, target_date, issued_date);

                    -- Frozen model running in parallel (model/shadow.py). Internal: no endpoint reads it.
                    CREATE TABLE IF NOT EXISTS shadow_predictions (
                        model_id TEXT NOT NULL,
                        zone_id TEXT NOT NULL,
                        species TEXT NOT NULL,
                        issued_date TEXT NOT NULL,
                        target_date TEXT NOT NULL,
                        score REAL NOT NULL,
                        better_than_pct REAL NOT NULL,
                        app_pct REAL,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (model_id, zone_id, species, issued_date, target_date)
                    );
                    """
                )
                # Safe additive schema migration for daily minimum temperature (nocturnal frost tracking)
                for tbl in ("daily_weather", "forecast_snapshots"):
                    # The test suite used to write invented weather here as if it were observed
                    conn.execute(f"DELETE FROM {tbl} WHERE source LIKE '%mock%'")
                    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                    if "temp_min_c" not in cols:
                        conn.execute(f"ALTER TABLE {tbl} ADD COLUMN temp_min_c REAL")
                # Safe additive schema migration for calendar_forecast_history.model_version
                cal_cols = {
                    r["name"] for r in conn.execute("PRAGMA table_info(calendar_forecast_history)").fetchall()
                }
                if "model_version" not in cal_cols:
                    conn.execute(
                        "ALTER TABLE calendar_forecast_history ADD COLUMN model_version TEXT NOT NULL DEFAULT 'legacy'"
                    )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_cal_fc_hist_mv_lookup "
                    "ON calendar_forecast_history (zone_id, species, model_version, target_date, issued_date)"
                )

    @staticmethod
    def _is_real_source(source: str) -> bool:
        s = str(source or "").lower()
        if not s:
            return False
        if "climatolog" in s or "scenario:" in s:
            return False
        return ("open-meteo" in s) or ("aemet" in s) or ("weather-store" in s) or ("ai-ensemble" in s)

    def upsert_series(
        self,
        zone_id: str,
        series: DailyWeatherSeries,
        today_iso: Optional[str] = None,
        save_snapshot: bool = True,
        asked_before: Optional[str] = None,
    ) -> int:
        """Persist real observed days (< today) and fresh forecast days (>= today).

        A day measured by stations is only replaced by another measurement with (almost) as many stations:
        never by the weather model nor by synthetic climatology. Days before `asked_before` without any station
        are marked as asked, so that the daily sync does not request them for ever.
        Returns the number of daily rows upserted.
        """
        if not zone_id or not series.dates or not self._is_real_source(series.source):
            return 0

        today_str = (today_iso or date.today().isoformat())[:10]
        today_dt = date.fromisoformat(today_str)
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        src_clean = str(series.source)
        share = series.station_share
        model_src = src_clean[len("aemet+"):] if src_clean.startswith("aemet+") else src_clean

        daily_rows: List[Tuple[Any, ...]] = []
        snap_rows: List[Tuple[Any, ...]] = []

        for i, d_str in enumerate(series.dates):
            d_iso = str(d_str)[:10]
            try:
                d_dt = date.fromisoformat(d_iso)
            except ValueError:
                continue
            # Strictly past days are observed/immutable; today and future are forecast
            is_obs = 1 if d_dt < today_dt else 0
            if share is None:
                day_src = src_clean
            elif share[i] > 0 and is_obs:
                day_src = f"{_DAY_TAG}{max(1, round(100 * float(share[i])))}+{model_src}"
            else:
                day_src = f"{_NONE_TAG}{model_src}" if asked_before and d_iso < asked_before else model_src
            tmin_val = (
                float(series.temp_min_c[i])
                if series.temp_min_c is not None and i < len(series.temp_min_c)
                else float(series.temp_2m_c[i]) - 4.0
            )
            row = (
                zone_id,
                d_iso,
                float(series.precip_mm[i]),
                float(series.temp_2m_c[i]),
                tmin_val,
                float(series.soil_temp_c[i]),
                float(series.soil_moisture[i]),
                float(series.wind_kmh[i]),
                float(series.et0_mm[i]),
                float(series.ref_elevation_m),
                day_src,
                is_obs,
                now_utc,
            )
            daily_rows.append(row)

            if save_snapshot and d_dt >= today_dt:
                lead = (d_dt - today_dt).days
                if 0 <= lead <= 16:
                    snap_rows.append(
                        (
                            zone_id,
                            today_str,
                            d_iso,
                            int(lead),
                            float(series.precip_mm[i]),
                            float(series.temp_2m_c[i]),
                            tmin_val,
                            float(series.soil_temp_c[i]),
                            float(series.soil_moisture[i]),
                            float(series.wind_kmh[i]),
                            float(series.et0_mm[i]),
                            float(series.ref_elevation_m),
                            src_clean,
                        )
                    )

        if not daily_rows:
            return 0

        if self._rest is not None:
            dates_in = [r[1] for r in daily_rows]
            existing = self.load_rows(zone_id, min(dates_in), max(dates_in))
            pg_daily: List[Dict[str, Any]] = []
            for r in daily_rows:
                d_iso = r[1]
                inc_obs = int(r[11])
                prev = existing.get(d_iso)
                if not self._replaces(prev, r):
                    continue
                eff_obs = max(int(prev.get("is_observed", 0)), inc_obs) if prev is not None else inc_obs
                pg_daily.append(
                    {
                        "zone_id": r[0],
                        "date_iso": d_iso,
                        "precip_mm": r[2],
                        "temp_2m_c": r[3],
                        "temp_min_c": r[4],
                        "soil_temp_c": r[5],
                        "soil_moisture": r[6],
                        "wind_kmh": r[7],
                        "et0_mm": r[8],
                        "ref_elevation_m": r[9],
                        "source": r[10],
                        "is_observed": eff_obs,
                        "updated_at": r[12],
                    }
                )
            if pg_daily:
                self._pg_upsert("daily_weather", pg_daily, on_conflict="zone_id,date_iso")
                self._cache_invalidate("rows", zone_id=zone_id)
            if snap_rows:
                pg_snaps = [
                    {
                        "zone_id": s[0],
                        "issued_date": s[1],
                        "target_date": s[2],
                        "lead_days": s[3],
                        "precip_mm": s[4],
                        "temp_2m_c": s[5],
                        "temp_min_c": s[6],
                        "soil_temp_c": s[7],
                        "soil_moisture": s[8],
                        "wind_kmh": s[9],
                        "et0_mm": s[10],
                        "ref_elevation_m": s[11],
                        "source": s[12],
                    }
                    for s in snap_rows
                ]
                self._pg_upsert("forecast_snapshots", pg_snaps, on_conflict="zone_id,issued_date,target_date")
                self._cache_invalidate("snap_today", zone_id=zone_id)
            return len(pg_daily)

        with self._lock:
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")  # read and write in one go: the web and the sync may run at once
                found = conn.execute(
                    "SELECT date, source, is_observed FROM daily_weather WHERE zone_id = ? AND date BETWEEN ? AND ?",
                    (zone_id, min(r[1] for r in daily_rows), max(r[1] for r in daily_rows)),
                ).fetchall()
                before = {str(f["date"]): dict(f) for f in found}
                daily_rows = [r for r in daily_rows if self._replaces(before.get(r[1]), r)]
                conn.executemany(
                    """
                    INSERT INTO daily_weather (
                        zone_id, date, precip_mm, temp_2m_c, temp_min_c, soil_temp_c, soil_moisture,
                        wind_kmh, et0_mm, ref_elevation_m, source, is_observed, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(zone_id, date) DO UPDATE SET
                        precip_mm = excluded.precip_mm,
                        temp_2m_c = excluded.temp_2m_c,
                        temp_min_c = excluded.temp_min_c,
                        soil_temp_c = excluded.soil_temp_c,
                        soil_moisture = excluded.soil_moisture,
                        wind_kmh = excluded.wind_kmh,
                        et0_mm = excluded.et0_mm,
                        ref_elevation_m = excluded.ref_elevation_m,
                        source = excluded.source,
                        is_observed = MAX(daily_weather.is_observed, excluded.is_observed),
                        updated_at = excluded.updated_at
                    """,
                    daily_rows,
                )

                if snap_rows:
                    conn.executemany(
                        """
                        INSERT OR REPLACE INTO forecast_snapshots (
                            zone_id, issued_date, target_date, lead_days,
                            precip_mm, temp_2m_c, temp_min_c, soil_temp_c, soil_moisture,
                            wind_kmh, et0_mm, ref_elevation_m, source
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        snap_rows,
                    )
        self._cache_invalidate("rows", zone_id=zone_id)
        if snap_rows:
            self._cache_invalidate("snap_today", zone_id=zone_id)
        return len(daily_rows)

    @staticmethod
    def _replaces(prev: Optional[Dict[str, Any]], row: Tuple[Any, ...]) -> bool:
        """Whether an incoming daily row may replace the stored one."""
        if prev is None or int(prev.get("is_observed", 0)) != 1:
            return True
        return int(row[11]) == 1 and _source_rank(row[10]) >= _source_rank(prev.get("source")) - 0.02

    def with_measured_days(
        self,
        zone_id: str,
        fresh: Dict[str, Dict[str, float]],
        start_iso: str,
        end_iso: str,
        ref_elev_m: float,
    ) -> Dict[str, Dict[str, float]]:
        """The station days just received plus the ones already stored, at the reference altitude.

        A stored day wins if more of the network was behind it: half an answer never replaces a full one.
        """
        out = {str(d)[:10]: dict(rec) for d, rec in fresh.items()}
        for d, row in self.load_rows(zone_id, start_iso, end_iso).items():
            share = station_share(row.get("source"))
            if share <= 0 or (d in out and float(out[d].get("station_share", 1.0)) >= share - 0.02):
                continue
            up = -0.0065 * (float(ref_elev_m) - float(row["ref_elevation_m"]))
            rec = {"temp_2m_c": float(row["temp_2m_c"]) + up, "wind_kmh": float(row["wind_kmh"]), "station_share": share}
            if share > 0.01:
                rec["precip_mm"] = float(row["precip_mm"])
            if row.get("temp_min_c") is not None:
                rec["temp_min_c"] = float(row["temp_min_c"]) + up
            out[d] = rec
        return out

    def has_forecast_snapshot_today(self, zone_id: str, issued_date: Optional[str] = None) -> bool:
        """Return True if at least one forecast_snapshot exists for (zone_id, issued_date)."""
        if not zone_id:
            return False
        issued_iso = (issued_date or date.today().isoformat())[:10]
        cache_key = ("snap_today", str(zone_id), issued_iso)
        hit, cached = self._cache_get(cache_key)
        if hit:
            return bool(cached)
        if self._rest is not None:
            rows = self._rest.request(
                "GET",
                "forecast_snapshots",
                params={
                    "zone_id": f"eq.{zone_id}",
                    "issued_date": f"eq.{issued_iso}",
                    "select": "target_date",
                    "limit": "1",
                },
            )
            found = bool(isinstance(rows, list) and rows)
            self._cache_set(cache_key, found)
            return found
        with self._lock:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT 1 FROM forecast_snapshots WHERE zone_id = ? AND issued_date = ? LIMIT 1",
                    (str(zone_id), issued_iso),
                ).fetchone()
                found = row is not None
        self._cache_set(cache_key, found)
        return found

    def load_rows(self, zone_id: str, start_iso: str, end_iso: str) -> Dict[str, Dict[str, Any]]:
        """Load stored daily rows for [start_iso..end_iso] keyed by YYYY-MM-DD."""
        s_iso, e_iso = start_iso[:10], end_iso[:10]
        cache_key = ("rows", str(zone_id), s_iso, e_iso)
        hit, cached = self._cache_get(cache_key)
        if hit:
            return {k: dict(v) for k, v in cached.items()}
        if self._rest is not None:
            raw = self._rest.select_all(
                "daily_weather",
                {
                    "zone_id": f"eq.{zone_id}",
                    "and": f"(date_iso.gte.{s_iso},date_iso.lte.{e_iso})",
                    "select": "date_iso,precip_mm,temp_2m_c,temp_min_c,soil_temp_c,soil_moisture,wind_kmh,et0_mm,ref_elevation_m,source,is_observed,updated_at",
                    "order": "date_iso.asc",
                },
            )
            out: Dict[str, Dict[str, Any]] = {}
            for r in raw:
                d_iso = str(r.get("date_iso") or r.get("date") or "")[:10]
                if not d_iso:
                    continue
                rec = dict(r)
                rec["date"] = d_iso
                out[d_iso] = rec
            self._cache_set(cache_key, {k: dict(v) for k, v in out.items()})
            return out
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    SELECT date, precip_mm, temp_2m_c, temp_min_c, soil_temp_c, soil_moisture,
                           wind_kmh, et0_mm, ref_elevation_m, source, is_observed, updated_at
                    FROM daily_weather
                    WHERE zone_id = ? AND date >= ? AND date <= ?
                    ORDER BY date ASC
                    """,
                    (zone_id, s_iso, e_iso),
                )
                out = {str(r["date"]): dict(r) for r in cur.fetchall()}
        self._cache_set(cache_key, {k: dict(v) for k, v in out.items()})
        return out

    def get_missing_observed_span(
        self,
        zone_id: str,
        start_iso: str,
        end_iso: str,
    ) -> Optional[Tuple[str, str]]:
        """Return (min_missing_date, max_missing_date) for days lacking is_observed=1 in [start..end]."""
        s_dt = date.fromisoformat(start_iso[:10])
        e_dt = date.fromisoformat(end_iso[:10])
        if e_dt < s_dt:
            return None
        rows = self.load_rows(zone_id, start_iso, end_iso)
        missing: List[str] = []
        cur = s_dt
        while cur <= e_dt:
            d_str = cur.isoformat()
            rec = rows.get(d_str)
            if not rec or int(rec.get("is_observed", 0)) != 1:
                missing.append(d_str)
            cur += timedelta(days=1)
        if not missing:
            return None
        return missing[0], missing[-1]

    def load_series(
        self,
        zone_id: str,
        start_iso: str,
        end_iso: str,
        require_all_observed: bool = False,
        source_label: Optional[str] = None,
    ) -> Optional[DailyWeatherSeries]:
        """Reconstruct a complete contiguous DailyWeatherSeries from SQLite if every day exists."""
        s_dt = date.fromisoformat(start_iso[:10])
        e_dt = date.fromisoformat(end_iso[:10])
        if e_dt < s_dt:
            return None

        rows = self.load_rows(zone_id, start_iso, end_iso)
        expected_dates: List[str] = []
        cur = s_dt
        while cur <= e_dt:
            d_str = cur.isoformat()
            rec = rows.get(d_str)
            if rec is None:
                return None
            if require_all_observed and int(rec.get("is_observed", 0)) != 1:
                return None
            expected_dates.append(d_str)
            cur += timedelta(days=1)

        return self._rows_to_series(rows, expected_dates, source_label=source_label)

    def load_stitched_with_fallback(
        self,
        zone_id: str,
        fallback_series: DailyWeatherSeries,
        min_stored_days: int = 7,
    ) -> Optional[DailyWeatherSeries]:
        """Overlay real stored days on top of a fallback climatology series during API outages.

        Preserves the real observed rain & soil memory from the previous 28 days instead
        of discarding them when the external API is offline.
        """
        if not fallback_series.dates:
            return None
        start_iso = fallback_series.dates[0]
        end_iso = fallback_series.dates[-1]
        rows = self.load_rows(zone_id, start_iso, end_iso)
        if len(rows) < min_stored_days:
            return None

        n = len(fallback_series.dates)
        precip = fallback_series.precip_mm.copy()
        temp_2m = fallback_series.temp_2m_c.copy()
        temp_min = (
            fallback_series.temp_min_c.copy()
            if fallback_series.temp_min_c is not None
            else (fallback_series.temp_2m_c - 4.0).copy()
        )
        soil_temp = fallback_series.soil_temp_c.copy()
        soil_moist = fallback_series.soil_moisture.copy()
        wind = fallback_series.wind_kmh.copy()
        et0 = fallback_series.et0_mm.copy()
        ref_elev = float(fallback_series.ref_elevation_m)

        matched = 0
        for i, d_str in enumerate(fallback_series.dates):
            rec = rows.get(d_str)
            if rec is None:
                continue
            matched += 1
            up = -0.0065 * (ref_elev - float(rec["ref_elevation_m"]))  # each stored day has its own altitude
            precip[i] = float(rec["precip_mm"])
            temp_2m[i] = float(rec["temp_2m_c"]) + up
            temp_min[i] = (
                float(rec["temp_min_c"])
                if rec.get("temp_min_c") is not None
                else float(rec["temp_2m_c"]) - 4.0
            ) + up
            soil_temp[i] = float(rec["soil_temp_c"]) + up
            soil_moist[i] = float(rec["soil_moisture"])
            wind[i] = float(rec["wind_kmh"])
            et0[i] = float(rec["et0_mm"])

        if matched < min_stored_days:
            return None

        src = (
            "weather-store-cached"
            if matched == n
            else f"weather-store-partial({matched}/{n})+{fallback_series.source}"
        )
        return DailyWeatherSeries(
            dates=list(fallback_series.dates),
            precip_mm=precip,
            temp_2m_c=temp_2m,
            soil_temp_c=soil_temp,
            soil_moisture=soil_moist,
            wind_kmh=wind,
            et0_mm=et0,
            ref_elevation_m=ref_elev,
            source=src,
            temp_min_c=temp_min,
        )

    @staticmethod
    def _carry_soil_moisture(past: DailyWeatherSeries, fresh: DailyWeatherSeries) -> np.ndarray:
        """Fade into the fresh days the rain-driven moisture correction the stored days already carry."""
        out = fresh.soil_moisture.astype(np.float64).copy()
        stored = {str(d)[:10]: i for i, d in enumerate(past.dates)}
        first = next(((j, stored[str(d)[:10]]) for j, d in enumerate(fresh.dates) if str(d)[:10] in stored), None)
        if first is None:
            return out
        j0, i0 = first
        # The first shared day's own rain gap is left out: the station fusion adds it afterwards
        delta = (float(past.soil_moisture[i0]) - out[j0]) - SOIL_MOISTURE_PER_MM * (
            float(past.precip_mm[i0]) - float(fresh.precip_mm[j0])
        )
        for j in range(j0, len(out)):
            out[j] = float(np.clip(out[j] + delta, 0.06, 0.50))
            delta *= SOIL_MOISTURE_DAILY_MEMORY
        return out

    @staticmethod
    def merge_series(
        past_series: DailyWeatherSeries,
        fresh_series: DailyWeatherSeries,
        source_label: Optional[str] = None,
    ) -> DailyWeatherSeries:
        """Merge stored past observed days with fresher API days (fresh takes precedence on overlap).

        Stored days sit at the AEMET station elevation and fresh ones at the API grid elevation, so stored
        temperatures are first moved to the fresh reference: otherwise the later station fusion would apply
        the lapse rate to them again on every read-and-store cycle.
        """
        shift = -0.0065 * (float(fresh_series.ref_elevation_m) - float(past_series.ref_elevation_m))
        fresh_sm = WeatherHistoryStore._carry_soil_moisture(past_series, fresh_series)
        by_date: Dict[str, Tuple[float, ...]] = {}
        for s, dt, sm in ((past_series, shift, past_series.soil_moisture), (fresh_series, 0.0, fresh_sm)):
            for i, d_str in enumerate(s.dates):
                tmin_i = (
                    float(s.temp_min_c[i])
                    if s.temp_min_c is not None and i < len(s.temp_min_c)
                    else float(s.temp_2m_c[i]) - 4.0
                )
                wdir_i = (
                    float(s.wind_dir_deg[i])
                    if s.wind_dir_deg is not None and i < len(s.wind_dir_deg)
                    else float("nan")
                )
                by_date[str(d_str)[:10]] = (
                    float(s.precip_mm[i]),
                    float(s.temp_2m_c[i]) + dt,
                    float(s.soil_temp_c[i]) + dt,
                    float(sm[i]),
                    float(s.wind_kmh[i]),
                    float(s.et0_mm[i]),
                    tmin_i + dt,
                    wdir_i,
                    0.0 if s.station_share is None else float(s.station_share[i]),
                )
        dates = sorted(by_date.keys())
        wdir_arr = np.array([by_date[d][7] for d in dates], dtype=np.float64)
        wind_dir_out = wdir_arr if np.any(np.isfinite(wdir_arr)) else None
        return DailyWeatherSeries(
            dates=dates,
            precip_mm=np.array([by_date[d][0] for d in dates], dtype=np.float64),
            temp_2m_c=np.array([by_date[d][1] for d in dates], dtype=np.float64),
            soil_temp_c=np.array([by_date[d][2] for d in dates], dtype=np.float64),
            soil_moisture=np.array([by_date[d][3] for d in dates], dtype=np.float64),
            wind_kmh=np.array([by_date[d][4] for d in dates], dtype=np.float64),
            et0_mm=np.array([by_date[d][5] for d in dates], dtype=np.float64),
            ref_elevation_m=float(fresh_series.ref_elevation_m),
            source=source_label or fresh_series.source,
            temp_min_c=np.array([by_date[d][6] for d in dates], dtype=np.float64),
            wind_dir_deg=wind_dir_out,
            station_share=np.array([by_date[d][8] for d in dates], dtype=np.float64),
        )

    def get_stats(self) -> Dict[str, Any]:
        """Return per-zone coverage summary (observed days, forecast days, snapshots)."""
        if self._rest is not None:
            dw_rows = self._rest.select_all(
                "daily_weather",
                {"select": "zone_id,date_iso,is_observed,updated_at", "order": "zone_id.asc,date_iso.asc"},
            )
            snaps = self._rest.select_all(
                "forecast_snapshots",
                {"select": "zone_id,issued_date,target_date", "order": "zone_id.asc,issued_date.asc,target_date.asc"},
            )
            by_zone: Dict[str, Dict[str, Any]] = {}
            for r in dw_rows:
                zid = str(r["zone_id"])
                d_iso = str(r["date_iso"])
                upd = str(r.get("updated_at") or "")
                obs = 1 if int(r.get("is_observed", 0)) == 1 else 0
                acc = by_zone.get(zid)
                if acc is None:
                    by_zone[zid] = {
                        "zone_id": zid,
                        "total_days": 1,
                        "observed_days": obs,
                        "min_date": d_iso,
                        "max_date": d_iso,
                        "last_updated": upd,
                    }
                else:
                    acc["total_days"] += 1
                    acc["observed_days"] += obs
                    if d_iso < acc["min_date"]:
                        acc["min_date"] = d_iso
                    if d_iso > acc["max_date"]:
                        acc["max_date"] = d_iso
                    if upd > acc["last_updated"]:
                        acc["last_updated"] = upd
            return {
                "backend": "supabase",
                "db_path": "supabase://daily_weather",
                "forecast_snapshot_rows": len(snaps),
                "zones": [by_zone[z] for z in sorted(by_zone)],
            }
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT zone_id,
                           COUNT(*) AS total_days,
                           SUM(CASE WHEN is_observed = 1 THEN 1 ELSE 0 END) AS observed_days,
                           MIN(date) AS min_date,
                           MAX(date) AS max_date,
                           MAX(updated_at) AS last_updated
                    FROM daily_weather
                    GROUP BY zone_id
                    ORDER BY zone_id ASC
                    """
                ).fetchall()
                snap_count = conn.execute("SELECT COUNT(*) FROM forecast_snapshots").fetchone()[0]
        return {
            "backend": "sqlite",
            "db_path": str(self.db_path),
            "forecast_snapshot_rows": int(snap_count),
            "zones": [dict(r) for r in rows],
        }

    def upsert_calendar_forecasts(
        self,
        zone_id: str,
        species: str,
        issued_date: str,
        rows: List[Dict[str, Any]],
        model_version: Optional[str] = None,
    ) -> int:
        """Persist daily calendar suitability forecasts to track day-to-day forecast drift.

        Skips user-specific `custom_*` circles so the shared table is never polluted, tags rows
        with `model_version`, and NEVER overwrites an existing non-null `uncertainty_pct` or
        `confidence_level` with `None`.
        """
        if not zone_id or not species or not issued_date or not rows:
            return 0
        zid = str(zone_id).strip()
        if zid.startswith("custom_"):
            return 0
        sp = str(species).strip()
        issued_iso = str(issued_date)[:10]
        mv = str(model_version or current_calendar_model_version())
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        params: List[Tuple[Any, ...]] = []
        for rec in rows:
            t_iso = str(rec.get("target_date") or rec.get("date") or "")[:10]
            if not t_iso:
                continue
            suit = rec.get("suitability_pct")
            if suit is None:
                continue
            unc = rec.get("uncertainty_pct")
            conf = rec.get("confidence_level")
            params.append(
                (
                    zid,
                    sp,
                    issued_iso,
                    t_iso,
                    round(float(suit), 1),
                    round(float(unc), 1) if unc is not None else None,
                    str(conf) if conf is not None else None,
                    now_utc,
                    mv,
                )
            )
        if not params:
            return 0
        if self._rest is not None:
            # Anti-NULL clobber: if any incoming row lacks uncertainty/confidence (e.g. Cloud Run
            # API replica without local weather_cache), preserve non-null values written by daily sync.
            existing_conf: Dict[str, Tuple[Optional[float], Optional[str]]] = {}
            if any(p[5] is None or p[6] is None for p in params):
                try:
                    prev_rows = self._rest.select_all(
                        "calendar_forecast_history",
                        {
                            "zone_id": f"eq.{zid}",
                            "species": f"eq.{sp}",
                            "issued_date": f"eq.{issued_iso}",
                            "select": "target_date,uncertainty_pct,confidence_level",
                            "order": "target_date.asc",
                        },
                    )
                    for r in prev_rows:
                        td = str(r.get("target_date") or "")[:10]
                        if td:
                            prev_u = round(float(r["uncertainty_pct"]), 1) if r.get("uncertainty_pct") is not None else None
                            prev_c = str(r["confidence_level"]) if r.get("confidence_level") is not None else None
                            existing_conf[td] = (prev_u, prev_c)
                except Exception:
                    existing_conf = {}

            pg_rows: List[Dict[str, Any]] = []
            for p in params:
                prev_u, prev_c = existing_conf.get(p[3], (None, None))
                pg_rows.append(
                    {
                        "zone_id": p[0],
                        "species": p[1],
                        "issued_date": p[2],
                        "target_date": p[3],
                        "suitability_pct": p[4],
                        "uncertainty_pct": p[5] if p[5] is not None else prev_u,
                        "confidence_level": p[6] if p[6] is not None else prev_c,
                        "updated_at": p[7],
                        "model_version": p[8],
                    }
                )
            try:
                self._pg_upsert(
                    "calendar_forecast_history",
                    pg_rows,
                    on_conflict="zone_id,species,issued_date,target_date",
                )
            except Exception as exc:
                if not _is_missing_model_version_error(exc):
                    raise
                # Graceful zero-downtime fallback before migration 004_calendar_model_version.sql is applied
                legacy_rows = [{k: v for k, v in row.items() if k != "model_version"} for row in pg_rows]
                self._pg_upsert(
                    "calendar_forecast_history",
                    legacy_rows,
                    on_conflict="zone_id,species,issued_date,target_date",
                )
            self._cache_invalidate("cal_hist", zone_id=zid, species=sp)
            self._cache_invalidate("cal_conf", zone_id=zid, species=sp)
            return len(pg_rows)
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT INTO calendar_forecast_history (
                        zone_id, species, issued_date, target_date,
                        suitability_pct, uncertainty_pct, confidence_level, updated_at, model_version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(zone_id, species, issued_date, target_date) DO UPDATE SET
                        suitability_pct = excluded.suitability_pct,
                        uncertainty_pct = COALESCE(excluded.uncertainty_pct, calendar_forecast_history.uncertainty_pct),
                        confidence_level = COALESCE(excluded.confidence_level, calendar_forecast_history.confidence_level),
                        updated_at = excluded.updated_at,
                        model_version = excluded.model_version
                    """,
                    params,
                )
        self._cache_invalidate("cal_hist", zone_id=zid, species=sp)
        self._cache_invalidate("cal_conf", zone_id=zid, species=sp)
        return len(params)

    def upsert_shadow_predictions(
        self,
        model_id: str,
        zone_id: str,
        issued_date: str,
        by_species: Dict[str, List[Dict[str, Any]]],
    ) -> int:
        """Log what the frozen model says next to what the app showed for the same day."""
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        issued = str(issued_date)[:10]
        if self._rest is not None:
            cal_rows = self._rest.select_all(
                "calendar_forecast_history",
                {
                    "zone_id": f"eq.{zone_id}",
                    "issued_date": f"eq.{issued}",
                    "select": "species,target_date,suitability_pct",
                    "order": "species.asc,target_date.asc",
                },
            )
            app_by_key = {
                (str(c["species"]), str(c["target_date"])[:10]): float(c["suitability_pct"])
                for c in cal_rows
                if c.get("suitability_pct") is not None
            }
            pg_rows: List[Dict[str, Any]] = []
            for species, rows in by_species.items():
                for r in rows:
                    t_iso = str(r["date"])[:10]
                    pg_rows.append(
                        {
                            "zone_id": str(zone_id),
                            "species": str(species),
                            "issued_date": issued,
                            "target_date": t_iso,
                            "model_version": str(model_id),
                            "score": float(r["score"]),
                            "better_than_pct": float(r["better_than_pct"]),
                            "app_pct": app_by_key.get((str(species), t_iso)),
                            "updated_at": now_utc,
                        }
                    )
            if pg_rows:
                self._pg_upsert(
                    "shadow_predictions",
                    pg_rows,
                    on_conflict="zone_id,species,issued_date,target_date,model_version",
                )
            return len(pg_rows)
        n = 0
        with self._lock:
            with self._connect() as conn:
                for species, rows in by_species.items():
                    for r in rows:
                        app = conn.execute(
                            "SELECT suitability_pct FROM calendar_forecast_history "
                            "WHERE zone_id = ? AND species = ? AND issued_date = ? AND target_date = ?",
                            (zone_id, species, issued, r["date"]),
                        ).fetchone()
                        conn.execute(
                            "INSERT OR REPLACE INTO shadow_predictions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (model_id, zone_id, species, issued, r["date"], r["score"], r["better_than_pct"], app[0] if app else None, now_utc),
                        )
                        n += 1
        return n

    def load_shadow_predictions(
        self,
        zone_id: str,
        model_id: Optional[str] = None,
        issued_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Load internal shadow model predictions (never exposed on public endpoints)."""
        if not zone_id:
            return []
        if self._rest is not None:
            params: Dict[str, str] = {
                "zone_id": f"eq.{zone_id}",
                "select": "zone_id,species,issued_date,target_date,model_version,score,better_than_pct,app_pct,updated_at",
                "order": "issued_date.asc,species.asc,target_date.asc",
            }
            if model_id:
                params["model_version"] = f"eq.{model_id}"
            if issued_date:
                params["issued_date"] = f"eq.{str(issued_date)[:10]}"
            rows = self._rest.select_all("shadow_predictions", params)
            out: List[Dict[str, Any]] = []
            for r in rows:
                rec = dict(r)
                rec["model_id"] = str(r.get("model_version") or "")
                out.append(rec)
            return out
        sql = (
            "SELECT model_id, zone_id, species, issued_date, target_date, score, better_than_pct, app_pct, updated_at "
            "FROM shadow_predictions WHERE zone_id = ?"
        )
        args: List[Any] = [str(zone_id)]
        if model_id:
            sql += " AND model_id = ?"
            args.append(str(model_id))
        if issued_date:
            sql += " AND issued_date = ?"
            args.append(str(issued_date)[:10])
        sql += " ORDER BY issued_date ASC, species ASC, target_date ASC"
        with self._lock:
            with self._connect() as conn:
                return [dict(r) for r in conn.execute(sql, args).fetchall()]

    def load_calendar_forecast_history(
        self,
        zone_id: str,
        species: str,
        target_dates: List[str],
        as_of_date: Optional[str] = None,
        model_version: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Load historical daily calendar forecast snapshots for a list of target dates,
        strictly isolated to `model_version` (defaults to `current_calendar_model_version()`).
        """
        clean_targets = sorted({str(d)[:10] for d in target_dates if d})
        if not zone_id or not species or not clean_targets:
            return {}
        zid = str(zone_id).strip()
        if zid.startswith("custom_"):
            return {d: [] for d in clean_targets}
        sp = str(species).strip()
        as_of_iso = str(as_of_date)[:10] if as_of_date else None
        mv = str(model_version or current_calendar_model_version())
        cache_key = ("cal_hist", zid, sp, tuple(clean_targets), as_of_iso, mv)
        hit, cached = self._cache_get(cache_key)
        if hit:
            return {k: [dict(p) for p in v] for k, v in cached.items()}

        grouped: Dict[str, List[Dict[str, Any]]] = {d: [] for d in clean_targets}
        if self._rest is not None:
            target_set = set(clean_targets)
            params: Dict[str, str] = {
                "zone_id": f"eq.{zid}",
                "species": f"eq.{sp}",
                "model_version": f"eq.{mv}",
                "and": f"(target_date.gte.{clean_targets[0]},target_date.lte.{clean_targets[-1]})",
                "select": "issued_date,target_date,suitability_pct,uncertainty_pct,confidence_level,updated_at,model_version",
                "order": "target_date.asc,issued_date.asc",
            }
            if as_of_iso:
                params["issued_date"] = f"lte.{as_of_iso}"
            try:
                raw_rows = self._rest.select_all("calendar_forecast_history", params)
            except Exception as exc:
                if _is_missing_model_version_error(exc):
                    # Pre-migration fallback: do not mix legacy rows into current drift history
                    self._cache_set(cache_key, {k: [] for k in grouped})
                    return grouped
                raise
            for row in raw_rows:
                t_iso = str(row["target_date"])[:10]
                iss_iso = str(row["issued_date"])[:10]
                if t_iso not in target_set or iss_iso > t_iso:
                    continue
                if as_of_iso and iss_iso > as_of_iso:
                    continue
                grouped.setdefault(t_iso, []).append(
                    {
                        "issued_date": iss_iso,
                        "suitability_pct": round(float(row["suitability_pct"]), 1),
                        "uncertainty_pct": round(float(row["uncertainty_pct"]), 1)
                        if row.get("uncertainty_pct") is not None
                        else None,
                        "confidence_level": str(row["confidence_level"])
                        if row.get("confidence_level") is not None
                        else None,
                        "updated_at": str(row.get("updated_at") or ""),
                        "model_version": str(row.get("model_version") or mv),
                    }
                )
            self._cache_set(cache_key, {k: [dict(p) for p in v] for k, v in grouped.items()})
            return grouped

        placeholders = ",".join("?" for _ in clean_targets)
        sql = (
            "SELECT issued_date, target_date, suitability_pct, uncertainty_pct, confidence_level, updated_at, model_version "
            "FROM calendar_forecast_history "
            f"WHERE zone_id = ? AND species = ? AND model_version = ? AND target_date IN ({placeholders}) "
            "AND issued_date <= target_date "
        )
        args: List[Any] = [zid, sp, mv, *clean_targets]
        if as_of_iso:
            sql += "AND issued_date <= ? "
            args.append(as_of_iso)
        sql += "ORDER BY target_date ASC, issued_date ASC"

        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(sql, args)
                for row in cur.fetchall():
                    t_iso = str(row["target_date"])
                    grouped.setdefault(t_iso, []).append(
                        {
                            "issued_date": str(row["issued_date"]),
                            "suitability_pct": round(float(row["suitability_pct"]), 1),
                            "uncertainty_pct": round(float(row["uncertainty_pct"]), 1)
                            if row["uncertainty_pct"] is not None
                            else None,
                            "confidence_level": str(row["confidence_level"])
                            if row["confidence_level"] is not None
                            else None,
                            "updated_at": str(row["updated_at"]),
                            "model_version": str(row["model_version"] or mv),
                        }
                    )
        self._cache_set(cache_key, {k: [dict(p) for p in v] for k, v in grouped.items()})
        return grouped

    def load_past_calendar_forecast_history(
        self,
        zone_id: str,
        species: str,
        target_dates: List[str],
        as_of_date: Optional[str] = None,
        preferred_model_version: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Load historical daily forecast trajectories for past target dates.

        Prefers `preferred_model_version`; for past dates that lack a multi-day history under the
        current model era (e.g. days recorded before a model update), falls back per-date to the
        single most recent `model_version` with saved predictions — never mixing versions on one curve.
        """
        clean_targets = sorted({str(d)[:10] for d in target_dates if d})
        if not zone_id or not species or not clean_targets:
            return {}
        zid = str(zone_id).strip()
        if zid.startswith("custom_"):
            return {d: [] for d in clean_targets}
        sp = str(species).strip()
        as_of_iso = str(as_of_date)[:10] if as_of_date else None
        pref_mv = str(preferred_model_version or current_calendar_model_version())

        grouped = self.load_calendar_forecast_history(
            zone_id=zid,
            species=sp,
            target_dates=clean_targets,
            as_of_date=as_of_iso,
            model_version=pref_mv,
        )
        need_fallback = [d for d in clean_targets if len(grouped.get(d) or []) < 2]
        if not need_fallback:
            return grouped

        cache_key = ("cal_hist_past_fb", zid, sp, tuple(need_fallback), as_of_iso, pref_mv)
        hit, cached = self._cache_get(cache_key)
        if hit:
            for d, pts in cached.items():
                if pts:
                    grouped[d] = [dict(p) for p in pts]
            return grouped

        by_date_mv: Dict[str, Dict[str, List[Dict[str, Any]]]] = {d: {} for d in need_fallback}
        fb_set = set(need_fallback)
        if self._rest is not None:
            params: Dict[str, str] = {
                "zone_id": f"eq.{zid}",
                "species": f"eq.{sp}",
                "and": f"(target_date.gte.{need_fallback[0]},target_date.lte.{need_fallback[-1]})",
                "select": "issued_date,target_date,suitability_pct,uncertainty_pct,confidence_level,updated_at,model_version",
                "order": "target_date.asc,issued_date.asc",
            }
            if as_of_iso:
                params["issued_date"] = f"lte.{as_of_iso}"
            try:
                raw_rows = self._rest.select_all("calendar_forecast_history", params)
            except Exception:
                raw_rows = []
            for row in raw_rows:
                t_iso = str(row["target_date"])[:10]
                iss_iso = str(row["issued_date"])[:10]
                if t_iso not in fb_set or iss_iso > t_iso:
                    continue
                if as_of_iso and iss_iso > as_of_iso:
                    continue
                row_mv = str(row.get("model_version") or "legacy")
                by_date_mv[t_iso].setdefault(row_mv, []).append(
                    {
                        "issued_date": iss_iso,
                        "suitability_pct": round(float(row["suitability_pct"]), 1),
                        "uncertainty_pct": round(float(row["uncertainty_pct"]), 1)
                        if row.get("uncertainty_pct") is not None
                        else None,
                        "confidence_level": str(row["confidence_level"])
                        if row.get("confidence_level") is not None
                        else None,
                        "updated_at": str(row.get("updated_at") or ""),
                        "model_version": row_mv,
                    }
                )
        else:
            placeholders = ",".join("?" for _ in need_fallback)
            sql = (
                "SELECT issued_date, target_date, suitability_pct, uncertainty_pct, confidence_level, updated_at, model_version "
                "FROM calendar_forecast_history "
                f"WHERE zone_id = ? AND species = ? AND target_date IN ({placeholders}) "
                "AND issued_date <= target_date "
            )
            args: List[Any] = [zid, sp, *need_fallback]
            if as_of_iso:
                sql += "AND issued_date <= ? "
                args.append(as_of_iso)
            sql += "ORDER BY target_date ASC, issued_date ASC"
            try:
                with self._lock:
                    with self._connect() as conn:
                        for row in conn.execute(sql, args).fetchall():
                            t_iso = str(row["target_date"])
                            row_mv = str(row["model_version"] or "legacy")
                            by_date_mv[t_iso].setdefault(row_mv, []).append(
                                {
                                    "issued_date": str(row["issued_date"]),
                                    "suitability_pct": round(float(row["suitability_pct"]), 1),
                                    "uncertainty_pct": round(float(row["uncertainty_pct"]), 1)
                                    if row["uncertainty_pct"] is not None
                                    else None,
                                    "confidence_level": str(row["confidence_level"])
                                    if row["confidence_level"] is not None
                                    else None,
                                    "updated_at": str(row["updated_at"]),
                                    "model_version": row_mv,
                                }
                            )
            except Exception:
                pass

        chosen_fb: Dict[str, List[Dict[str, Any]]] = {}
        for d in need_fallback:
            candidates = by_date_mv.get(d) or {}
            if not candidates:
                continue
            cur_pts = grouped.get(d) or []
            # Pick a single consistent model_version: prefer >=2 points, then newest issued_date, then most points
            best_mv, best_pts = max(
                candidates.items(),
                key=lambda kv: (
                    1 if len(kv[1]) >= 2 else 0,
                    1 if kv[0] == pref_mv else 0,
                    kv[1][-1]["issued_date"],
                    len(kv[1]),
                ),
            )
            if len(best_pts) > len(cur_pts) or (not cur_pts and best_pts):
                chosen_fb[d] = best_pts
                grouped[d] = [dict(p) for p in best_pts]

        self._cache_set(cache_key, {k: [dict(p) for p in v] for k, v in chosen_fb.items()})
        return grouped

    def load_today_calendar_confidence(
        self,
        zone_id: str,
        species: str,
        issued_date: str,
        target_dates: List[str],
        model_version: Optional[str] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Hydrate today's persisted `uncertainty_pct` and `confidence_level` from the daily sync job.

        Allows stateless Cloud Run API replicas (which lack local `weather_cache/openmeteo_aifs_ifs_*.json`)
        to render exact forecast confidence bands written by `scripts/sync_weather_store.py`.
        """
        clean_targets = sorted({str(d)[:10] for d in target_dates if d})
        if not zone_id or not species or not issued_date or not clean_targets:
            return {}
        zid = str(zone_id).strip()
        if zid.startswith("custom_"):
            return {}
        sp = str(species).strip()
        issued_iso = str(issued_date)[:10]
        mv = str(model_version or current_calendar_model_version())
        cache_key = ("cal_conf", zid, sp, issued_iso, tuple(clean_targets), mv)
        hit, cached = self._cache_get(cache_key)
        if hit:
            return {k: dict(v) for k, v in cached.items()}

        out: Dict[str, Dict[str, Any]] = {}
        target_set = set(clean_targets)
        if self._rest is not None:
            params: Dict[str, str] = {
                "zone_id": f"eq.{zid}",
                "species": f"eq.{sp}",
                "issued_date": f"eq.{issued_iso}",
                "model_version": f"eq.{mv}",
                "and": f"(target_date.gte.{clean_targets[0]},target_date.lte.{clean_targets[-1]})",
                "select": "target_date,uncertainty_pct,confidence_level",
                "order": "target_date.asc",
            }
            try:
                raw_rows = self._rest.select_all("calendar_forecast_history", params)
            except Exception as exc:
                if not _is_missing_model_version_error(exc):
                    raise
                # Pre-migration fallback: issued_date == today is already today's fresh sync
                params.pop("model_version", None)
                raw_rows = self._rest.select_all("calendar_forecast_history", params)
            for row in raw_rows:
                t_iso = str(row.get("target_date") or "")[:10]
                if t_iso not in target_set:
                    continue
                if row.get("uncertainty_pct") is None or row.get("confidence_level") is None:
                    continue
                out[t_iso] = {
                    "uncertainty_pct": round(float(row["uncertainty_pct"]), 1),
                    "confidence_level": str(row["confidence_level"]),
                }
            self._cache_set(cache_key, {k: dict(v) for k, v in out.items()})
            return out

        placeholders = ",".join("?" for _ in clean_targets)
        sql = (
            "SELECT target_date, uncertainty_pct, confidence_level "
            "FROM calendar_forecast_history "
            f"WHERE zone_id = ? AND species = ? AND issued_date = ? AND model_version = ? "
            f"AND target_date IN ({placeholders}) "
            "AND uncertainty_pct IS NOT NULL AND confidence_level IS NOT NULL"
        )
        args: List[Any] = [zid, sp, issued_iso, mv, *clean_targets]
        with self._lock:
            with self._connect() as conn:
                for row in conn.execute(sql, args).fetchall():
                    t_iso = str(row["target_date"])
                    out[t_iso] = {
                        "uncertainty_pct": round(float(row["uncertainty_pct"]), 1),
                        "confidence_level": str(row["confidence_level"]),
                    }
        self._cache_set(cache_key, {k: dict(v) for k, v in out.items()})
        return out

    @staticmethod
    def is_divergence_cache_fresh(
        lat: float,
        lon: float,
        today: Optional[date] = None,
        max_age_days: int = 2,
        cache_dir: Optional[Path] = None,
    ) -> bool:
        """Verify that the local cached multi-model spread file is no older than `max_age_days`."""
        cdir = cache_dir or (DATA_DIR / "weather_cache")
        if not cdir.exists():
            return False
        today_dt = today or date.today()
        prefix = f"openmeteo_aifs_ifs_{lat:.3f}_{lon:.3f}_"
        exact = cdir / f"{prefix}{today_dt.isoformat()}.json"
        if exact.exists():
            return True
        matches = sorted(cdir.glob(f"{prefix}*.json"), reverse=True)
        if not matches:
            return False
        latest = matches[0]
        stem_date = latest.stem[len(prefix):][:10]
        try:
            file_dt = date.fromisoformat(stem_date)
        except ValueError:
            return False
        return 0 <= (today_dt - file_dt).days <= max(0, int(max_age_days))

    @staticmethod
    def _rows_to_series(
        rows: Dict[str, Dict[str, Any]],
        dates: List[str],
        source_label: Optional[str] = None,
    ) -> DailyWeatherSeries:
        ref_elev = float(rows[dates[-1]]["ref_elevation_m"])
        # Rows saved with and without station data have different reference elevations
        shift = np.array([-0.0065 * (ref_elev - float(rows[d]["ref_elevation_m"])) for d in dates])
        all_obs = all(int(rows[d].get("is_observed", 0)) == 1 for d in dates)
        has_aifs = any("+aifs" in str(rows[d].get("source", "")) for d in dates)
        has_aemet = any("aemet" in str(rows[d].get("source", "")).lower() for d in dates)
        base_src = (
            "weather-store-observed"
            if all_obs
            else ("weather-store-cached+aifs" if has_aifs else "weather-store-cached")
        )
        default_src = f"aemet+{base_src}" if has_aemet else base_src
        temp_2m = np.array([float(rows[d]["temp_2m_c"]) for d in dates], dtype=np.float64)
        temp_min = np.array(
            [
                float(rows[d]["temp_min_c"])
                if rows[d].get("temp_min_c") is not None
                else float(rows[d]["temp_2m_c"]) - 4.0
                for d in dates
            ],
            dtype=np.float64,
        )
        return DailyWeatherSeries(
            dates=dates,
            precip_mm=np.array([float(rows[d]["precip_mm"]) for d in dates], dtype=np.float64),
            temp_2m_c=temp_2m + shift,
            soil_temp_c=np.array([float(rows[d]["soil_temp_c"]) for d in dates], dtype=np.float64) + shift,
            soil_moisture=np.array([float(rows[d]["soil_moisture"]) for d in dates], dtype=np.float64),
            wind_kmh=np.array([float(rows[d]["wind_kmh"]) for d in dates], dtype=np.float64),
            et0_mm=np.array([float(rows[d]["et0_mm"]) for d in dates], dtype=np.float64),
            ref_elevation_m=ref_elev,
            source=source_label or default_src,
            temp_min_c=temp_min + shift,
            station_share=np.array([station_share(rows[d].get("source")) for d in dates], dtype=np.float64),
        )

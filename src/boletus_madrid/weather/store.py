"""Persistent SQLite weather history & forecast snapshot store per study zone.

Eliminates redundant historical API downloads by storing immutable past observed days
(Open-Meteo / AEMET fused) locally, and provides graceful offline degradation when
external weather APIs are temporarily unreachable.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import threading
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from ..config import DATA_DIR
from .open_meteo import SOIL_MOISTURE_DAILY_MEMORY, SOIL_MOISTURE_PER_MM, DailyWeatherSeries


DEFAULT_WEATHER_DB = DATA_DIR / "weather_history.db"


class WeatherHistoryStore:
    """Thread-safe persistent daily weather archive & forecast snapshot store."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_WEATHER_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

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
    ) -> int:
        """Persist real observed days (< today) and fresh forecast days (>= today).

        Never overwrites real observed records with synthetic climatology or lower-trust
        forecast rows. Returns the number of daily rows upserted.
        """
        if not zone_id or not series.dates or not self._is_real_source(series.source):
            return 0

        today_str = (today_iso or date.today().isoformat())[:10]
        today_dt = date.fromisoformat(today_str)
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        src_clean = str(series.source)
        is_aemet_fused = "aemet" in src_clean.lower()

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
                src_clean,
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

        with self._lock:
            with self._connect() as conn:
                # Preserve existing observed AEMET-fused rows unless incoming is also observed & AEMET-fused
                if is_aemet_fused:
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
                        WHERE daily_weather.is_observed = 0 OR excluded.is_observed = 1
                        """,
                        daily_rows,
                    )
                else:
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
                        WHERE (daily_weather.is_observed = 0)
                           OR (excluded.is_observed = 1 AND lower(daily_weather.source) NOT LIKE '%aemet%')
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
        return len(daily_rows)

    def load_rows(self, zone_id: str, start_iso: str, end_iso: str) -> Dict[str, Dict[str, Any]]:
        """Load stored daily rows for [start_iso..end_iso] keyed by YYYY-MM-DD."""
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
                    (zone_id, start_iso[:10], end_iso[:10]),
                )
                return {str(r["date"]): dict(r) for r in cur.fetchall()}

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
            precip[i] = float(rec["precip_mm"])
            temp_2m[i] = float(rec["temp_2m_c"])
            temp_min[i] = (
                float(rec["temp_min_c"])
                if rec.get("temp_min_c") is not None
                else float(rec["temp_2m_c"]) - 4.0
            )
            soil_temp[i] = float(rec["soil_temp_c"])
            soil_moist[i] = float(rec["soil_moisture"])
            wind[i] = float(rec["wind_kmh"])
            et0[i] = float(rec["et0_mm"])
            ref_elev = float(rec["ref_elevation_m"])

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
        by_date: Dict[str, Tuple[float, float, float, float, float, float, float, float]] = {}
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
        )

    def get_stats(self) -> Dict[str, Any]:
        """Return per-zone coverage summary (observed days, forecast days, snapshots)."""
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
    ) -> int:
        """Persist daily calendar suitability forecasts to track day-to-day forecast drift."""
        if not zone_id or not species or not issued_date or not rows:
            return 0
        issued_iso = str(issued_date)[:10]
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
                    str(zone_id),
                    str(species),
                    issued_iso,
                    t_iso,
                    round(float(suit), 1),
                    round(float(unc), 1) if unc is not None else None,
                    str(conf) if conf is not None else None,
                    now_utc,
                )
            )
        if not params:
            return 0
        with self._lock:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT INTO calendar_forecast_history (
                        zone_id, species, issued_date, target_date,
                        suitability_pct, uncertainty_pct, confidence_level, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(zone_id, species, issued_date, target_date) DO UPDATE SET
                        suitability_pct = excluded.suitability_pct,
                        uncertainty_pct = excluded.uncertainty_pct,
                        confidence_level = excluded.confidence_level,
                        updated_at = excluded.updated_at
                    """,
                    params,
                )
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

    def load_calendar_forecast_history(
        self,
        zone_id: str,
        species: str,
        target_dates: List[str],
        as_of_date: Optional[str] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Load historical daily calendar forecast snapshots for a list of target dates."""
        clean_targets = sorted({str(d)[:10] for d in target_dates if d})
        if not zone_id or not species or not clean_targets:
            return {}
        placeholders = ",".join("?" for _ in clean_targets)
        sql = (
            "SELECT issued_date, target_date, suitability_pct, uncertainty_pct, confidence_level, updated_at "
            "FROM calendar_forecast_history "
            f"WHERE zone_id = ? AND species = ? AND target_date IN ({placeholders}) "
            "AND issued_date <= target_date "
        )
        args: List[Any] = [str(zone_id), str(species), *clean_targets]
        if as_of_date:
            sql += "AND issued_date <= ? "
            args.append(str(as_of_date)[:10])
        sql += "ORDER BY target_date ASC, issued_date ASC"

        grouped: Dict[str, List[Dict[str, Any]]] = {d: [] for d in clean_targets}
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
                        }
                    )
        return grouped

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
        )

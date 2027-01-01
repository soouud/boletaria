"""Unit tests for calendar_forecast_history model_version isolation, anti-NULL clobber, and confidence hydration."""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Optional

from boletus_madrid.weather.store import WeatherHistoryStore, current_calendar_model_version


class _FakeSupabaseRest:
    """In-memory PostgREST double for testing Supabase mode of WeatherHistoryStore."""

    def __init__(self, *, missing_model_version: bool = False):
        self.missing_model_version = missing_model_version
        self.rows: Dict[tuple, Dict[str, Any]] = {}
        self.post_bodies: List[List[Dict[str, Any]]] = []

    def request(
        self,
        method: str,
        table: str,
        params: Optional[Dict[str, str]] = None,
        body: Any = None,
        prefer: Optional[str] = None,
    ) -> Any:
        assert table == "calendar_forecast_history"
        if method == "POST":
            assert isinstance(body, list)
            if self.missing_model_version and any("model_version" in r for r in body):
                raise RuntimeError("PGRST204: Could not find the 'model_version' column in schema cache")
            self.post_bodies.append([dict(r) for r in body])
            for r in body:
                key = (r["zone_id"], r["species"], r["issued_date"], r["target_date"])
                self.rows[key] = dict(r)
            return []
        raise AssertionError(f"Unexpected method {method}")

    def select_all(self, table: str, params: Dict[str, str]) -> List[Dict[str, Any]]:
        assert table == "calendar_forecast_history"
        if self.missing_model_version and (
            "model_version" in params or "model_version" in str(params.get("select", ""))
        ):
            raise RuntimeError("PGRST204: Could not find the 'model_version' column in schema cache")
        out: List[Dict[str, Any]] = []
        for r in self.rows.values():
            if "zone_id" in params and r["zone_id"] != params["zone_id"][3:]:
                continue
            if "species" in params and r["species"] != params["species"][3:]:
                continue
            if "issued_date" in params:
                iv = params["issued_date"]
                if iv.startswith("eq.") and r["issued_date"] != iv[3:]:
                    continue
                if iv.startswith("lte.") and r["issued_date"] > iv[4:]:
                    continue
            if "model_version" in params and r.get("model_version", "legacy") != params["model_version"][3:]:
                continue
            out.append(dict(r))
        out.sort(key=lambda x: (x["target_date"], x["issued_date"]))
        return out


def test_current_calendar_model_version_is_deterministic_and_formatted():
    v1 = current_calendar_model_version(force_refresh=True)
    v2 = current_calendar_model_version()
    assert v1 == v2
    assert re.fullmatch(r"v3-[0-9a-f]{8}", v1)


def test_sqlite_legacy_migration_and_model_version_isolation(tmp_path: Path):
    db_path = tmp_path / "legacy_weather.db"
    # Create a pre-004 SQLite database without the `model_version` column
    with sqlite3.connect(str(db_path)) as conn:
        conn.executescript(
            """
            CREATE TABLE calendar_forecast_history (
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
            INSERT INTO calendar_forecast_history VALUES
                ('guadarrama_lozoya', 'edulis', '2026-12-26', '2026-12-29', 71.1, 2.0, 'alta', '2026-12-26T08:00:00Z');
            """
        )

    store = WeatherHistoryStore(db_path=db_path)
    cur_mv = current_calendar_model_version()

    # Upsert a post-deploy row under the current model_version
    written = store.upsert_calendar_forecasts(
        "guadarrama_lozoya",
        "edulis",
        "2026-12-29",
        [{"target_date": "2026-12-29", "suitability_pct": 7.3, "uncertainty_pct": 0.0, "confidence_level": "alta"}],
    )
    assert written == 1

    # Default load returns ONLY current model_version rows (never mixes 71.1% legacy cliff with 7.3% current!)
    hist = store.load_calendar_forecast_history("guadarrama_lozoya", "edulis", ["2026-12-29"])
    pts = hist["2026-12-29"]
    assert len(pts) == 1
    assert pts[0]["issued_date"] == "2026-12-29"
    assert pts[0]["suitability_pct"] == 7.3
    assert pts[0]["model_version"] == cur_mv

    # Explicit legacy audit still finds the pre-migration row untouched
    legacy_hist = store.load_calendar_forecast_history(
        "guadarrama_lozoya", "edulis", ["2026-12-29"], model_version="legacy"
    )
    assert len(legacy_hist["2026-12-29"]) == 1
    assert legacy_hist["2026-12-29"][0]["suitability_pct"] == 71.1


def test_sqlite_anti_null_clobber_custom_skip_and_confidence_hydration(tmp_path: Path):
    store = WeatherHistoryStore(db_path=tmp_path / "weather.db")

    # 1. Daily sync persists real uncertainty_pct & confidence_level
    assert (
        store.upsert_calendar_forecasts(
            "guadarrama_lozoya",
            "edulis",
            "2026-10-10",
            [
                {"target_date": "2026-10-12", "suitability_pct": 54.0, "uncertainty_pct": 6.5, "confidence_level": "media"},
                {"target_date": "2026-10-13", "suitability_pct": 61.0, "uncertainty_pct": 9.0, "confidence_level": "baja"},
            ],
        )
        == 2
    )

    # 2. Stateless API replica without local weather_cache re-upserts with None -> MUST NOT clobber!
    assert (
        store.upsert_calendar_forecasts(
            "guadarrama_lozoya",
            "edulis",
            "2026-10-10",
            [
                {"target_date": "2026-10-12", "suitability_pct": 55.2, "uncertainty_pct": None, "confidence_level": None},
                {"target_date": "2026-10-13", "suitability_pct": 61.0, "uncertainty_pct": None, "confidence_level": None},
            ],
        )
        == 2
    )

    conf = store.load_today_calendar_confidence(
        "guadarrama_lozoya", "edulis", "2026-10-10", ["2026-10-12", "2026-10-13", "2026-10-14"]
    )
    assert conf == {
        "2026-10-12": {"uncertainty_pct": 6.5, "confidence_level": "media"},
        "2026-10-13": {"uncertainty_pct": 9.0, "confidence_level": "baja"},
    }

    hist = store.load_calendar_forecast_history("guadarrama_lozoya", "edulis", ["2026-10-12"])
    assert hist["2026-10-12"][0]["suitability_pct"] == 55.2
    assert hist["2026-10-12"][0]["uncertainty_pct"] == 6.5
    assert hist["2026-10-12"][0]["confidence_level"] == "media"

    # 3. User custom_* circles are strictly skipped (never pollute shared table)
    assert (
        store.upsert_calendar_forecasts(
            "custom_mi_setal_123",
            "edulis",
            "2026-10-10",
            [{"target_date": "2026-10-12", "suitability_pct": 80.0, "uncertainty_pct": 4.0, "confidence_level": "alta"}],
        )
        == 0
    )
    assert store.load_calendar_forecast_history("custom_mi_setal_123", "edulis", ["2026-10-12"]) == {"2026-10-12": []}
    assert store.load_today_calendar_confidence("custom_mi_setal_123", "edulis", "2026-10-10", ["2026-10-12"]) == {}


def test_supabase_anti_null_clobber_and_pre_migration_fallback():
    rest = _FakeSupabaseRest(missing_model_version=False)
    store = WeatherHistoryStore(rest=rest)

    # Daily sync writes real confidence
    assert (
        store.upsert_calendar_forecasts(
            "soria_urbion",
            "niscalo",
            "2026-11-05",
            [{"target_date": "2026-11-08", "suitability_pct": 68.0, "uncertainty_pct": 5.5, "confidence_level": "media"}],
        )
        == 1
    )
    # API replica re-upserts with None -> preserves existing 5.5 / "media" before POSTing
    assert (
        store.upsert_calendar_forecasts(
            "soria_urbion",
            "niscalo",
            "2026-11-05",
            [{"target_date": "2026-11-08", "suitability_pct": 68.5, "uncertainty_pct": None, "confidence_level": None}],
        )
        == 1
    )
    last_row = rest.post_bodies[-1][0]
    assert last_row["uncertainty_pct"] == 5.5
    assert last_row["confidence_level"] == "media"
    assert last_row["model_version"] == current_calendar_model_version()

    conf = store.load_today_calendar_confidence("soria_urbion", "niscalo", "2026-11-05", ["2026-11-08"])
    assert conf == {"2026-11-08": {"uncertainty_pct": 5.5, "confidence_level": "media"}}

    # Pre-migration Supabase (before 004_calendar_model_version.sql is applied) degrades cleanly without 500
    rest_old = _FakeSupabaseRest(missing_model_version=True)
    store_old = WeatherHistoryStore(rest=rest_old)
    assert (
        store_old.upsert_calendar_forecasts(
            "soria_urbion",
            "niscalo",
            "2026-11-05",
            [{"target_date": "2026-11-08", "suitability_pct": 68.0, "uncertainty_pct": 5.5, "confidence_level": "media"}],
        )
        == 1
    )
    assert "model_version" not in rest_old.post_bodies[-1][0]
    # History safely returns empty pre-migration rather than crashing or mixing legacy rows
    assert store_old.load_calendar_forecast_history("soria_urbion", "niscalo", ["2026-11-08"]) == {"2026-11-08": []}
    # Today's confidence still hydrates cleanly even pre-migration
    assert store_old.load_today_calendar_confidence("soria_urbion", "niscalo", "2026-11-05", ["2026-11-08"]) == {
        "2026-11-08": {"uncertainty_pct": 5.5, "confidence_level": "media"}
    }


def test_supabase_migration_004_exists_and_is_idempotent():
    mig = Path(__file__).resolve().parents[1] / "deploy" / "supabase" / "004_calendar_model_version.sql"
    sql = mig.read_text(encoding="utf-8")
    assert "ADD COLUMN IF NOT EXISTS model_version" in sql
    assert "idx_cal_fc_hist_mv_lookup" in sql
    assert "service_role" in sql
    assert "NOTIFY pgrst" in sql


def test_past_calendar_forecast_history_falls_back_single_era_without_mixing(tmp_path: Path):
    db_path = tmp_path / "past_hist.db"
    store = WeatherHistoryStore(db_path=db_path)
    cur_mv = current_calendar_model_version()

    # Target 2026-12-30 has a 4-day trajectory under a prior model version ("v3-prev0001")
    for iss, pct in (("2026-12-20", 42.0), ("2026-12-25", 35.0), ("2026-12-28", 29.0), ("2026-12-30", 24.0)):
        store.upsert_calendar_forecasts(
            "guadarrama_lozoya",
            "edulis",
            iss,
            [{"target_date": "2026-12-30", "suitability_pct": pct, "uncertainty_pct": 4.0, "confidence_level": "media"}],
            model_version="v3-prev0001",
        )
    # Also store a single legacy row on 2026-12-20 -> must NOT be mixed into v3-prev0001
    store.upsert_calendar_forecasts(
        "guadarrama_lozoya",
        "edulis",
        "2026-12-21",
        [{"target_date": "2026-12-30", "suitability_pct": 88.0}],
        model_version="legacy",
    )

    # Strict loader still isolates to current version
    strict = store.load_calendar_forecast_history("guadarrama_lozoya", "edulis", ["2026-12-30"])
    assert strict["2026-12-30"] == []

    # Past-day loader falls back to the single best prior era without mixing versions
    past = store.load_past_calendar_forecast_history(
        "guadarrama_lozoya",
        "edulis",
        ["2026-12-30"],
        as_of_date="2027-01-01",
        preferred_model_version=cur_mv,
    )
    pts = past["2026-12-30"]
    assert len(pts) == 4
    assert {p["model_version"] for p in pts} == {"v3-prev0001"}
    assert [p["issued_date"] for p in pts] == ["2026-12-20", "2026-12-25", "2026-12-28", "2026-12-30"]


def test_cuenta_calendar_chart_ux_defaults_and_interactions():
    html = (Path(__file__).resolve().parents[1] / "web" / "cuenta.html").read_text(encoding="utf-8")
    # Ten years, as in the calendar cells and the map: with two, the same day showed two numbers
    assert 'let driftHistWindow = "10y";' in html
    assert '<button type="button" data-hist-win="10y" class="is-active">10 años</button>' in html
    assert "opacity: 0.52;" not in html
    assert 'closest("[data-drift-col], [data-drift-pick]")' in html
    assert "Cómo evolucionó la previsión (−10d) para el " in html

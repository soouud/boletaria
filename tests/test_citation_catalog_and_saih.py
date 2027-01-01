"""Tests for unified mushroom citation catalog hygiene & SAIH Duero rain-gauge shadow collector."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
from typing import Any, Dict, List

import yaml

from boletus_madrid.weather.saih import (
    SAIH_CONFIG_PATH,
    compute_daily_rain_delta,
    load_saih_catalog,
    record_saih_daily_shadow,
    summarize_zones_from_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]
TRAINING = ROOT / "data" / "training"


def test_unified_open_citations_strict_license_and_hygiene():
    open_csv = TRAINING / "citas_unificadas_libres.csv"
    credits_csv = TRAINING / "citas_unificadas_creditos.csv"
    exam_csv = TRAINING / "citas_unificadas_solo_examen_ids.csv"
    summary_json = TRAINING / "catalogo_citas_resumen.json"

    for p in (open_csv, credits_csv, exam_csv, summary_json):
        assert p.exists(), f"Missing unified catalog artifact: {p}"

    with open_csv.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 700
    allowed_groups = {"edulis", "pinophilus", "aereus", "reticulatus", "niscalo", "cardo", "colmenillas"}
    seen = set()
    datasets_used = set()

    for r in rows:
        # Strict commercial-safe open license whitelist
        assert r["licencia"] in {"CC0", "CC BY"}, r
        assert r["seta"] in allowed_groups, r
        assert "eryngium" not in r["especie"].lower(), "Host plant leaked into mushroom citations"
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", r["fecha"]), r["fecha"]
        assert r["fecha"][5:] != "01-01"
        lat, lon = float(r["lat"]), float(r["lon"])
        assert 36.0 <= lat <= 44.5 and -10.0 <= lon <= 4.5
        assert r["es_inaturalist"] in {"0", "1"}
        # Privacy: no observer name columns
        assert "recorded_by" not in r and "recordedBy" not in r
        key = (r["seta"], r["fecha"], r["lat"], r["lon"])
        assert key not in seen, f"Duplicate citation: {key}"
        seen.add(key)
        if r["dataset"]:
            datasets_used.add(r["dataset"])

    with credits_csv.open(encoding="utf-8") as f:
        credit_rows = list(csv.DictReader(f))
    credit_ds = {r["dataset"] for r in credit_rows}
    assert datasets_used.issubset(credit_ds)

    with exam_csv.open(encoding="utf-8") as f:
        exam_rows = list(csv.DictReader(f))
    assert len(exam_rows) >= 1500
    # Eval-only CSV must store IDs/metadata only (never full NC coordinates)
    assert "lat" not in exam_rows[0] and "lon" not in exam_rows[0]

    summary = json.loads(summary_json.read_text(encoding="utf-8"))
    assert summary["libres_entrenables"]["total"] == len(rows)
    assert summary["solo_examen_ids"]["total"] == len(exam_rows)


def test_saih_pluviometers_catalog_covers_all_10_zones():
    zones_cfg = yaml.safe_load((ROOT / "config" / "madrid_zones.yaml").read_text(encoding="utf-8"))
    expected_zones = {z for z, c in (zones_cfg.get("zones") or zones_cfg).items() if not c.get("hidden")}
    cat = load_saih_catalog(SAIH_CONFIG_PATH)
    assert set(cat["zones"].keys()) == expected_zones
    # Key Duero mountain comarcas have direct close mountain gauges
    for zid in ("soria_pinar_grande", "soria_urbion", "burgos_pinares", "segovia_montes", "cantalojas_galve"):
        gauges = cat["zones"][zid]["pluviometers"]
        assert len(gauges) >= 3, zid
        assert all(g["elev_m"] > 800 for g in gauges)


def test_saih_daily_delta_handles_normal_oct1_reset_and_glitches():
    prev = {
        "PL-46": {"p_anio_mm": 410.0},
        "PL-47": {"p_anio_mm": 500.0},
        "2000": {"p_anio_mm": 350.0},
    }
    curr = {
        "PL-46": {"p_anio_mm": 424.6},  # +14.6 mm rain
        "PL-47": {"p_anio_mm": 500.0},  # 0.0 mm
        "2000": {"p_anio_mm": 999.0},   # >250 mm glitch -> rejected
    }
    deltas = compute_daily_rain_delta(prev, curr, prev_date_iso="2026-11-10", curr_date_iso="2026-11-11")
    assert deltas == {"PL-46": 14.6, "PL-47": 0.0}

    # Oct 1 hydrological year reset: cumulative resets from 620.0 -> 8.4 mm
    oct1 = compute_daily_rain_delta(
        {"PL-46": {"p_anio_mm": 620.0}},
        {"PL-46": {"p_anio_mm": 8.4}},
        prev_date_iso="2026-09-30",
        curr_date_iso="2026-10-01",
    )
    assert oct1 == {"PL-46": 8.4}


class _FakeRest:
    """Matches the real `SupabaseRest.request(...)` interface used by `SupabaseDocuments`."""

    def __init__(self) -> None:
        self.rows: Dict[str, Dict[str, Any]] = {}

    def request(
        self,
        method: str,
        table: str,
        params: Any = None,
        body: Any = None,
        prefer: str = "",
    ) -> Any:
        assert table == "app_documents"
        params = params or {}
        if method == "GET":
            key = str(params.get("key", "")).replace("eq.", "")
            return [self.rows[key]] if key in self.rows else []
        if method == "POST":
            assert body["user_id"] is None and body["version"] == 1
            self.rows[body["key"]] = {"key": body["key"], "data": body["data"], "version": 1}
            return None
        if method == "PATCH":
            key = str(params.get("key", "")).replace("eq.", "")
            cur = self.rows.get(key)
            if not cur or f"eq.{cur['version']}" != params.get("version"):
                return []
            cur["data"] = body["data"]
            cur["version"] = body["version"]
            return [{"version": cur["version"]}]
        raise AssertionError(f"Unexpected method {method}")


class _FakeStore:
    def __init__(self) -> None:
        self._rest = _FakeRest()


def test_saih_shadow_recorder_persists_two_days_and_computes_zone_rain():
    store = _FakeStore()
    cat = load_saih_catalog(SAIH_CONFIG_PATH)
    snap_d1 = {
        "PL-46": {"codigo": "PL-46", "p_anio_mm": 400.0, "p_hora_mm": 0.0, "temp_c": 4.0},
        "2101": {"codigo": "2101", "p_anio_mm": 280.0, "p_hora_mm": 0.0, "temp_c": 5.0},
    }
    snap_d2 = {
        "PL-46": {"codigo": "PL-46", "p_anio_mm": 412.0, "p_hora_mm": 1.2, "temp_c": 3.5},
        "2101": {"codigo": "2101", "p_anio_mm": 286.0, "p_hora_mm": 0.4, "temp_c": 4.5},
    }

    r1 = record_saih_daily_shadow(store, "2027-01-01", snapshot=snap_d1, catalog=cat)
    assert r1["ok"] is True and r1["persisted_supabase"] is True and r1["deltas_computed"] == 0
    assert store._rest.rows["saih-duero-daily"]["version"] == 1

    r2 = record_saih_daily_shadow(store, "2027-01-02", snapshot=snap_d2, catalog=cat)
    assert r2["ok"] is True and r2["persisted_supabase"] is True and r2["deltas_computed"] == 2
    assert store._rest.rows["saih-duero-daily"]["version"] == 2
    saved = store._rest.rows["saih-duero-daily"]["data"]["days"]["2027-01-02"]
    assert saved["deltas_mm"] == {"2101": 6.0, "PL-46": 12.0}
    z_pg = saved["zones"]["soria_pinar_grande"]
    assert z_pg["active_gauges"] == 2
    assert 6.0 < z_pg["rain_24h_mm"] < 12.0

    # Direct summary helper sanity check
    summ = summarize_zones_from_snapshot(cat, snap_d2, saved["deltas_mm"])
    assert summ["soria_pinar_grande"]["rain_24h_mm"] == z_pg["rain_24h_mm"]


def test_saih_daily_delta_rejects_multiday_gaps_and_frozen_sensors():
    prev = {
        "PL-46": {"p_anio_mm": 410.0, "actualizacion": "2026-11-10 06:30"},
        "PL-47": {"p_anio_mm": 500.0, "actualizacion": "2026-11-10 06:30"},
    }
    curr = {
        "PL-46": {"p_anio_mm": 438.0, "actualizacion": "2026-11-13 06:30"},
        "PL-47": {"p_anio_mm": 500.0, "actualizacion": "2026-11-10 06:30"},
    }
    # 3-day gap: never attribute 3 days of rain to a single day
    assert compute_daily_rain_delta(prev, curr, prev_date_iso="2026-11-10", curr_date_iso="2026-11-13") == {}

    # Consecutive day, but PL-47 is frozen (unchanged `actualizacion`): must be skipped, not recorded as 0.0 mm
    curr_next = {
        "PL-46": {"p_anio_mm": 414.5, "actualizacion": "2026-11-11 06:30"},
        "PL-47": {"p_anio_mm": 500.0, "actualizacion": "2026-11-10 06:30"},
    }
    assert compute_daily_rain_delta(prev, curr_next, prev_date_iso="2026-11-10", curr_date_iso="2026-11-11") == {
        "PL-46": 4.5
    }


def test_saih_keeps_the_first_reading_of_the_day(monkeypatch):
    """A second run in the afternoon must not turn 24 h of rain into 36 today and 12 tomorrow."""
    from boletus_madrid.storage import supabase_data

    saved = {}

    class _Docs:
        def __init__(self, rest):
            pass

        def get(self, key):
            return saved.get(key, (None, 0))

        def put(self, key, data, version, user_id=None):
            saved[key] = (data, version + 1)

    class _Store:
        _rest = object()

    monkeypatch.setattr(supabase_data, "SupabaseDocuments", _Docs)
    cat = {"zones": {"z": {"pluviometers": [{"codigo": "A", "distance_km": 5}]}}}
    for day, hour, mm in (("2027-02-01", "06:30", 300), ("2027-02-02", "06:30", 310), ("2027-02-02", "18:00", 325), ("2027-02-03", "06:30", 330)):
        record_saih_daily_shadow(_Store(), day, {"A": {"codigo": "A", "actualizacion": f"{day} {hour}", "p_anio_mm": mm}}, cat)
    days = next(iter(saved.values()))[0]["days"]
    assert days["2027-02-02"]["deltas_mm"] == {"A": 10.0}
    assert days["2027-02-03"]["deltas_mm"] == {"A": 20.0}

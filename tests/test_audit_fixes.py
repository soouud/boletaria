"""Regression tests for Phases 1-3 backend security, memory, cache, and cleanup fixes."""

from __future__ import annotations

import atexit
import gc
import json
from pathlib import Path
import weakref

import numpy as np
import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.auth import AuthStore, InvalidCredentialsError
from boletus_madrid.model.engine import (
    ALLOWED_CONTOUR_STEPS_M,
    BoletusEngine,
    MultiZoneEngine,
    normalize_contour_step_m,
)
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.recolector.service import RecolectorService
from boletus_madrid.storage import MediaStorage
from boletus_madrid.weather.downscale import terrain_terms


@pytest.fixture(scope="module")
def shared_engine():
    return MultiZoneEngine()


def _make_app(tmp_path: Path, engine, *, monkeypatch=None):
    if monkeypatch is not None:
        monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    acc_store = AccountStore(account_path=tmp_path / "user_account.json")
    f_store = FindingsStore(db_path=tmp_path / "findings.db")
    auth_store = AuthStore(db_path=tmp_path / "auth.db", jwt_secret="audit-test-jwt-secret")
    app = create_app(
        engine=engine,
        findings_store=f_store,
        account_store=acc_store,
        auth_store=auth_store,
    )
    app.config["TESTING"] = True
    return app, acc_store, auth_store


def _register_and_auth_header(client, email: str, password: str = "secret123", name: str = "User"):
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "name": name, "adult": True},
    )
    assert resp.status_code == 201, resp.get_json()
    data = resp.get_json()
    return data["user"]["user_id"], {"Authorization": f"Bearer {data['access_token']}"}


def test_lock_plan_switch_and_email_immutability_on_register_and_login(tmp_path, shared_engine, monkeypatch):
    monkeypatch.setenv("BOLETARIA_LOCK_PLAN_SWITCH", "true")
    monkeypatch.setenv("BOLETARIA_ADMIN_KEY", "adm-secret")
    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()

    uid, hdr = _register_and_auth_header(client, "alice@example.com", name="Alice")

    # Admin downgrades Alice to Explorer
    r_adm = client.post(
        "/api/account/profile",
        headers={**hdr, "X-Boletaria-Admin-Key": "adm-secret"},
        json={"plan": "Explorer"},
    )
    assert r_adm.status_code == 200
    assert r_adm.get_json()["user"]["plan"] == "Explorer"

    # Attempt bypass via POST /api/account/register (must neither reset plan nor overwrite email)
    r_reg = client.post(
        "/api/account/register",
        headers=hdr,
        json={"name": "Alice Hack", "email": "admin@boletaria.es"},
    )
    assert r_reg.status_code == 201
    user_after_reg = r_reg.get_json()["user"]
    assert user_after_reg["plan"] == "Explorer"
    assert user_after_reg["email"] == "alice@example.com"
    assert user_after_reg["name"] == "Alice Hack"

    # Attempt email overwrite via POST /api/account/login (must preserve email and plan)
    r_log = client.post(
        "/api/account/login",
        headers=hdr,
        json={"email": "attacker@boletaria.es", "name": "Alice Login"},
    )
    assert r_log.status_code == 200
    user_after_log = r_log.get_json()["user"]
    assert user_after_log["plan"] == "Explorer"
    assert user_after_log["email"] == "alice@example.com"

    # Even with BOLETARIA_LOCK_PLAN_SWITCH=false, authenticated users cannot reset plan or overwrite email via /register
    monkeypatch.setenv("BOLETARIA_LOCK_PLAN_SWITCH", "false")
    r_reg2 = client.post(
        "/api/account/register",
        headers=hdr,
        json={"name": "Alice Still", "email": "spoofed@boletaria.es"},
    )
    assert r_reg2.status_code == 201
    u2 = r_reg2.get_json()["user"]
    assert u2["plan"] == "Explorer"
    assert u2["email"] == "alice@example.com"


def test_max_content_length_413_json(tmp_path, shared_engine, monkeypatch):
    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    assert app.config["MAX_CONTENT_LENGTH"] == 20 * 1024 * 1024

    # Lower cap on this test app instance to trigger Flask's 413 handler quickly without allocating >20 MB
    app.config["MAX_CONTENT_LENGTH"] = 256
    client = app.test_client()
    resp = client.post(
        "/api/contact",
        data=json.dumps({"email": "big@example.com", "message": "x" * 1024}),
        content_type="application/json",
    )
    assert resp.status_code == 413
    body = resp.get_json()
    assert isinstance(body, dict)
    assert body.get("code") == "PAYLOAD_TOO_LARGE"
    assert "error" in body


def test_contours_step_clamping_and_cache_bound(tmp_path, shared_engine, monkeypatch):
    assert normalize_contour_step_m(25) == 50
    assert normalize_contour_step_m(50) == 50
    assert normalize_contour_step_m(74) == 50
    assert normalize_contour_step_m(76) == 100
    assert normalize_contour_step_m(120) == 100
    assert normalize_contour_step_m(151) == 200
    assert normalize_contour_step_m(500) == 200

    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()
    zone = shared_engine.default_zone_id
    z_eng = shared_engine.engines[zone]

    with z_eng._cache_lock:
        z_eng._contours_geojson_cache.clear()
    with shared_engine._cache_lock:
        shared_engine._contours_by_zone.clear()

    # Attack with many distinct step values; cache must only ever contain steps in {50, 100, 200}
    for raw_step in (25, 33, 60, 88, 100, 130, 180, 250, 400):
        resp = client.get(f"/api/contours?step={raw_step}&zones={zone}")
        assert resp.status_code == 200
        assert resp.get_json()["type"] == "FeatureCollection"

    assert set(z_eng._contours_geojson_cache.keys()).issubset(set(ALLOWED_CONTOUR_STEPS_M))
    assert len(z_eng._contours_geojson_cache) <= 3
    cached_steps = {step for step, zid in shared_engine._contours_by_zone.keys() if zid == zone}
    assert cached_steps.issubset(set(ALLOWED_CONTOUR_STEPS_M))


def test_find_improving_sectors_live_cache(shared_engine, monkeypatch):
    zone = shared_engine.default_zone_id
    z_eng = shared_engine.engines[zone]
    shared_engine.invalidate_cache()

    calls = {"count": 0}

    def _stub_find(
        species="edulis",
        base_date="2026-10-18",
        days=10,
        scenario="autumn_bloom",
        use_live_weather=False,
        top_n=5,
        custom_circle=None,
    ):
        calls["count"] += 1
        delta = 5.0 if species == "edulis" else 0.2
        return {
            "zone_name": z_eng.cfg.name,
            "weather_source": "open-meteo-live",
            "sectors": [
                {
                    "sector_name": "Pinar Demo",
                    "delta_pct": delta,
                    "future_peak_pct": 72.0,
                    "lon": -3.83,
                    "lat": 40.86,
                }
            ],
        }

    monkeypatch.setattr(z_eng, "find_improving_sectors", _stub_find)

    for sp, expected_mode in (("edulis", "improving"), ("pinophilus", "best_resilient")):
        calls["count"] = 0
        res1 = shared_engine.find_improving_sectors(
            species=sp,
            base_date="2026-10-18",
            days=4,
            scenario="autumn_bloom",
            use_live_weather=True,
            top_n=3,
            zone_id=zone,
        )
        res2 = shared_engine.find_improving_sectors(
            species=sp,
            base_date="2026-10-18",
            days=4,
            scenario="autumn_bloom",
            use_live_weather=True,
            top_n=3,
            zone_id=zone,
        )
        assert calls["count"] == 1
        assert res1["mode"] == expected_mode
        assert res1 == res2


def test_recolector_service_no_atexit_strong_ref_leak(tmp_path, shared_engine, monkeypatch):
    registered = []
    unregistered = []
    orig_reg = atexit.register
    orig_unreg = atexit.unregister
    monkeypatch.setattr(atexit, "register", lambda fn, *a, **kw: (registered.append(fn), orig_reg(fn, *a, **kw))[1])
    monkeypatch.setattr(atexit, "unregister", lambda fn: (unregistered.append(fn), orig_unreg(fn))[1])

    acc = AccountStore(account_path=tmp_path / "acc_leak.json")
    svc = RecolectorService(engine=shared_engine, account_store=acc)
    assert registered == []

    # Registering and shutting down the vision atexit hook must unregister cleanly and drop all strong refs
    svc._register_vision_atexit()
    assert len(registered) == 1
    handler_ref = weakref.ref(svc._atexit_handler)
    registered.clear()

    svc._shutdown_vision_worker()
    assert len(unregistered) == 1
    unregistered.clear()
    gc.collect()
    assert handler_ref() is None

    # Service must be garbage-collectable with no strong reference retained by atexit
    ref = weakref.ref(svc)
    del svc
    gc.collect()
    assert ref() is None


def test_delete_watch_filtered_by_zone_and_species(tmp_path, shared_engine, monkeypatch):
    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()
    _, hdr = _register_and_auth_header(client, "watches@example.com", name="Watcher")

    entries = [
        {"date": "2026-10-24", "zone_id": "guadarrama_lozoya", "species": "edulis", "label": "A"},
        {"date": "2026-10-24", "zone_id": "guadarrama_lozoya", "species": "pinophilus", "label": "B"},
        {"date": "2026-10-24", "zone_id": "soria_pinar_grande", "species": "edulis", "label": "C"},
    ]
    for e in entries:
        r = client.post("/api/notifications/watches", headers=hdr, json=e)
        assert r.status_code == 201

    # Filtered delete removes only the exact (date, zone_id, species) watch
    r_del_one = client.delete(
        "/api/notifications/watches/2026-10-24?zone_id=guadarrama_lozoya&species=edulis",
        headers=hdr,
    )
    assert r_del_one.status_code == 200
    remaining = r_del_one.get_json()["watches"]
    assert len(remaining) == 2
    assert {(w["zone_id"], w["species"]) for w in remaining} == {
        ("guadarrama_lozoya", "pinophilus"),
        ("soria_pinar_grande", "edulis"),
    }

    # Unfiltered delete keeps backwards compatibility and removes all watches on that date
    r_del_all = client.delete("/api/notifications/watches/2026-10-24", headers=hdr)
    assert r_del_all.status_code == 200
    assert r_del_all.get_json()["watches"] == []


def test_runs_in_production_detects_k_service(tmp_path, shared_engine, monkeypatch):
    monkeypatch.delenv("BOLETARIA_ENV", raising=False)
    monkeypatch.setenv("K_SERVICE", "boletaria-api")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "prod-secret-for-test")

    auth = AuthStore(db_path=tmp_path / "auth_k.db", jwt_secret="prod-secret-for-test")
    with pytest.raises(InvalidCredentialsError):
        auth.login_google(email="bypass@example.com")

    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()
    r = client.post(
        "/api/auth/register",
        json={"email": "kuser@example.com", "password": "password123", "name": "K", "adult": True},
    )
    assert r.status_code == 201
    set_cookie = r.headers.get("Set-Cookie", "")
    assert "Secure" in set_cookie


def test_invalid_numeric_params_return_400(tmp_path, shared_engine, monkeypatch):
    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()

    assert client.get("/api/improving_sectors?days=abc").status_code == 400
    assert client.get("/api/improving_sectors?top_n=xyz").status_code == 400
    assert client.get("/api/forecast?days=notanint").status_code == 400
    assert client.get("/api/forecast?lon=bad&lat=40.8").status_code == 400
    assert client.get("/api/inspect?lon=-3.83&lat=40.86&hour=nope").status_code == 400
    assert client.get("/tiles/layer/suitability/11/1002/769.png?hour=nope").status_code == 400
    assert client.post(
        "/api/account/custom-zones",
        json={"name": "Bad Radius", "center_lon": -3.83, "center_lat": 40.86, "radius_km": "invalid"},
    ).status_code == 400
    assert client.post(
        "/api/account/custom-zones",
        json={"name": "Null Radius", "center_lon": -3.83, "center_lat": 40.86, "radius_km": None},
    ).status_code == 400


def test_contact_associates_authenticated_user_and_allows_anonymous(tmp_path, shared_engine, monkeypatch):
    app, acc_store, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()

    # Anonymous contact still succeeds with user_id=None
    r_anon = client.post(
        "/api/contact",
        json={"name": "Anon", "email": "anon@example.com", "message": "Mensaje anónimo de prueba."},
    )
    assert r_anon.status_code == 201

    # Authenticated contact attaches user_id
    uid, hdr = _register_and_auth_header(client, "contactuser@example.com", name="Contact User")
    r_auth = client.post(
        "/api/contact",
        headers=hdr,
        json={"name": "Contact User", "email": "contactuser@example.com", "message": "Mensaje autenticado."},
    )
    assert r_auth.status_code == 201

    saved = json.loads(acc_store.contacts_path.read_text(encoding="utf-8"))
    by_email = {row["email"]: row for row in saved}
    assert by_email["anon@example.com"]["user_id"] is None
    assert by_email["contactuser@example.com"]["user_id"] == uid


def test_static_cache_control_and_media_gcs_removed(tmp_path, shared_engine, monkeypatch):
    app, _, _ = _make_app(tmp_path, shared_engine, monkeypatch=monkeypatch)
    client = app.test_client()

    r_ver = client.get("/static/styles.css?v=123")
    if r_ver.status_code == 200:
        assert r_ver.headers.get("Cache-Control") == "public, max-age=31536000, immutable"

    r_img = client.get("/static/images/edulis.png")
    if r_img.status_code == 200:
        assert r_img.headers.get("Cache-Control") == "public, max-age=86400"

    # GCS backend & info() removed from MediaStorage
    with pytest.raises(ValueError):
        MediaStorage(backend="gcs", local_root=tmp_path / "m")
    assert not hasattr(MediaStorage, "info")


def test_terrain_terms_float32_and_shared_weather_store(shared_engine):
    z_eng = shared_engine.engines[shared_engine.default_zone_id]
    terms = terrain_terms(z_eng.static, 1350.0)
    assert all(arr.dtype == np.float32 for arr in terms.values())

    # All loaded zones share the exact same WeatherHistoryStore instance
    loaded_zones = list(shared_engine.engines.keys())[:2]
    stores = [shared_engine.engines[zid]._weather_store for zid in loaded_zones]
    assert all(st is shared_engine._weather_store for st in stores)

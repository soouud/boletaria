"""What a user saves must survive the container: every test opens the app twice, with a brand-new disk each time."""

import io
from pathlib import Path
import sys
import threading

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake_supabase import SERVICE_KEY, FakeSupabase

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.recolector.service import RecolectorService
from boletus_madrid.storage.supabase_data import DocumentConflict, StorageUnavailable, documents_from_env

PDF = b"%PDF-1.4 justificante"
PIN = {"species": "edulis", "lon": -3.85, "lat": 40.85, "date": "2026-10-16", "found": True, "notes": "bajo el pino"}


@pytest.fixture(scope="module")
def pilot_dir(tmp_path_factory):
    cfg = load_pilot_config()
    cfg.resolution_m = 300.0
    folder = tmp_path_factory.mktemp("pilot")
    save_raster_stack(folder, *build_pilot_static_layers(cfg))
    return folder, cfg


@pytest.fixture
def cloud(monkeypatch, vision_answers):
    fake = FakeSupabase()
    for name, value in {
        "BOLETARIA_STORAGE_BACKEND": "supabase", "SUPABASE_URL": fake.url, "SUPABASE_SERVICE_ROLE_KEY": SERVICE_KEY,
        "BOLETARIA_INVITE_ONLY": "0", "BOLETARIA_JWT_SECRET": "solo-para-pruebas", "BOLETARIA_LOCK_PLAN_SWITCH": "0",
    }.items():
        monkeypatch.setenv(name, value)
    for name in ("BOLETARIA_AUTH_BACKEND", "SUPABASE_JWT_SECRET", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    yield fake
    for uid in list(fake.users):
        fake._auth("DELETE", f"/auth/v1/admin/users/{uid}", None)
    fake.close()


@pytest.fixture
def container(pilot_dir, tmp_path_factory):
    """Start the app as a new Cloud Run instance: empty disk, nothing shared with the others."""

    def start():
        disk = tmp_path_factory.mktemp("contenedor")
        engine = BoletusEngine(pilot_dir=pilot_dir[0], cfg=pilot_dir[1])
        app = create_app(engine=engine, account_path=disk / "account.json")
        app.disk = disk
        return app

    return start


def _register(app, name):
    client = app.test_client()
    res = client.post("/api/auth/register", json={"adult": True,
        "email": f"{name}@example.com", "password": "clave-de-prueba", "name": name})
    assert res.status_code == 201, res.get_json()
    return client, {"Authorization": f"Bearer {res.get_json()['access_token']}"}, res.get_json()["user_id"]


def _photo():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (120, 80, 40)).save(buf, "PNG")
    return buf.getvalue()


def _fill_account(client, auth):
    """Save one of everything a user can save."""
    ok = lambda r: (r.get_json(), pytest.fail(str(r.get_json())) if r.status_code >= 300 else None)[0]
    ok(client.post("/api/findings", json={**PIN, "kg": 1.25}, headers=auth))
    ok(client.post("/api/account/harvests", json={"date": "2026-10-16", "species": "edulis", "kg": 2}, headers=auth))
    ok(client.post("/api/account/custom-zones", json={
        "name": "Mi pinar", "center_lon": -3.85, "center_lat": 40.85, "radius_km": 1}, headers=auth))
    ok(client.post("/api/account/permits", data={
        "coto_name": "Rascafría", "code": "R-1", "document": (io.BytesIO(PDF), "permiso.pdf")}, headers=auth))
    ok(client.post("/api/recolector/vision", data={"file": (io.BytesIO(_photo()), "foto.png")}, headers=auth))
    ok(client.post("/api/account/profile", json={"plan": "Pro Recolector", "name": "Ana Sierra"}, headers=auth))
    ok(client.post("/api/notifications/register", json={"token": "ExponentPushToken[x]"}, headers=auth))
    ok(client.post("/api/notifications/watches", json={
        "date": "2026-10-20", "zone_id": "guadarrama_lozoya", "species": "edulis"}, headers=auth))


def test_everything_survives_a_new_container(cloud, container):
    first = container()
    client, auth, uid = _register(first, "ana")
    _fill_account(client, auth)

    client = container().test_client()
    account = client.get("/api/account", headers=auth).get_json()
    assert account["user"]["plan"] == "Pro Recolector" and account["user"]["name"] == "Ana Sierra"
    assert [z["name"] for z in account["custom_zones"]] == ["Mi pinar"]
    assert 2.0 in [h["kg"] for h in account["harvests"]]

    pin = client.get("/api/findings", headers=auth).get_json()["items"][0]
    assert {k: pin[k] for k in PIN} == PIN and pin["kg"] == 1.25 and isinstance(pin["id"], int)

    permit = next(p for p in account["permits"] if p["coto_name"] == "Rascafría")
    assert client.get(permit["document_url"], headers=auth).data == PDF
    assert client.get(account["vision_images"][0]["image_url"], headers=auth).data == _photo()
    assert len(client.get("/api/notifications/watches", headers=auth).get_json()["watches"]) == 1

    # Nothing of a signed-in user may stay behind on a disk that gets wiped
    leftovers = [p.name for p in first.disk.rglob("*") if p.is_file() and uid in str(p)]
    assert leftovers == []


def test_users_cannot_reach_each_other(cloud, container):
    app = container()
    ana, ana_auth, _ = _register(app, "ana")
    _fill_account(ana, ana_auth)
    beto, beto_auth, _ = _register(app, "beto")

    pin = ana.get("/api/findings", headers=ana_auth).get_json()["items"][0]
    permit = next(p for p in ana.get("/api/account", headers=ana_auth).get_json()["permits"] if p["code"] == "R-1")
    assert beto.get("/api/findings", headers=beto_auth).get_json()["items"] == []
    assert beto.get(permit["document_url"], headers=beto_auth).status_code == 404
    assert beto.delete(f"/api/findings/{pin['id']}", headers=beto_auth).status_code == 404
    assert beto.patch(f"/api/findings/{pin['id']}", json={"species": "aereus"}, headers=beto_auth).status_code == 404
    assert ana.get("/api/findings", headers=ana_auth).get_json()["items"][0]["species"] == "edulis"
    # Anonymous visitors neither see nor add anything in the shared tables
    anon = app.test_client()
    assert anon.get("/api/findings").get_json()["items"] == []


def test_edit_and_delete_a_finding(cloud, container):
    client, auth, _ = _register(container(), "ana")
    client.post("/api/findings", json=PIN, headers=auth)
    fid = client.get("/api/findings", headers=auth).get_json()["items"][0]["id"]
    assert client.get("/api/findings", headers=auth).get_json()["items"][0]["kg"] is None
    assert client.patch(f"/api/findings/{fid}", json={"species": "aereus"}, headers=auth).status_code == 200
    assert client.get("/api/findings", headers=auth).get_json()["items"][0]["species"] == "aereus"
    assert client.delete(f"/api/findings/{fid}", headers=auth).status_code == 200
    assert client.get("/api/findings", headers=auth).get_json()["items"] == []
    assert client.post("/api/findings", json={**PIN, "date": "ayer"}, headers=auth).status_code == 400


def test_two_containers_do_not_erase_each_other(cloud, container):
    apps = [container(), container()]
    _, auth, _ = _register(apps[0], "ana")
    failures = []

    def save(app, offset):
        client = app.test_client()
        for i in range(6):
            res = client.post("/api/account/harvests", json={
                "date": "2026-10-16", "species": "edulis", "kg": offset + i}, headers=auth)
            if res.status_code >= 300:
                failures.append(res.get_json())

    threads = [threading.Thread(target=save, args=(app, 1 + 10 * n)) for n, app in enumerate(apps)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert failures == []
    kilos = {h["kg"] for h in apps[0].test_client().get("/api/account", headers=auth).get_json()["harvests"]}
    assert kilos >= {float(k) for k in [*range(1, 7), *range(11, 17)]}


def test_an_outage_is_an_error_and_never_an_empty_account(cloud, container):
    client, auth, _ = _register(container(), "ana")
    _fill_account(client, auth)
    cloud.down = True
    for res in (
        client.get("/api/account", headers=auth),
        client.get("/api/findings", headers=auth),
        client.post("/api/findings", json=PIN, headers=auth),
        client.post("/api/account/profile", json={"name": "Otra"}, headers=auth),
        container().test_client().get("/api/account", headers=auth),
    ):
        assert res.status_code == 503 and "No se ha perdido nada" in res.get_json()["error"]
    cloud.down = False
    account = client.get("/api/account", headers=auth).get_json()
    assert account["user"]["name"] == "Ana Sierra" and account["user"]["plan"] == "Pro Recolector"


def test_deleting_the_account_removes_everything(cloud, container):
    client, auth, uid = _register(container(), "ana")
    _fill_account(client, auth)
    docs = documents_from_env()
    assert docs.get(AccountStore.document_key(uid))[0] and cloud.files
    assert client.delete("/api/auth/account", headers=auth).status_code == 200
    assert docs.get(AccountStore.document_key(uid)) == (None, 0) and docs.get(f"usage:{uid}") == (None, 0)
    for table in ("findings", "push_tokens", "calendar_watches"):
        assert docs.rest.select_all(table, {"user_id": f"eq.{uid}", "order": "num_id"}) == []
    assert cloud.files == {} and uid not in cloud.users
    assert client.get("/api/account", headers=auth).status_code == 401


def test_quotas_are_shared_between_containers(cloud, container, monkeypatch):
    monkeypatch.setenv("RECOLECTOR_DAILY_USER_LIMIT", "3")
    apps = [container(), container()]
    _, auth, _ = _register(apps[0], "ana")
    codes = [apps[i % 2].test_client().post(
        "/api/recolector/chat", json={"message": f"¿Qué tal Rascafría? {i}"}, headers=auth).status_code
        for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_the_gemini_cap_is_shared_and_fails_closed(cloud, monkeypatch):
    docs = documents_from_env()
    docs.delete("gemini_budget")
    monkeypatch.setenv("RECOLECTOR_GLOBAL_DAILY_GEMINI_CAP", "2")
    assert [RecolectorService._try_reserve_global_gemini_call() for _ in range(3)] == [True, True, False]
    assert RecolectorService.get_global_gemini_budget_status()["cap_reached"]
    cloud.down = True
    assert RecolectorService._try_reserve_global_gemini_call() is False
    cloud.down = False
    docs.delete("gemini_budget")


def test_a_stale_version_is_rejected(cloud):
    docs = documents_from_env()
    docs.delete("prueba")
    assert docs.put("prueba", {"a": 1}, version=0) == 1
    assert docs.put("prueba", {"a": 2}, version=1) == 2
    for stale in (0, 1):
        with pytest.raises(DocumentConflict):
            docs.put("prueba", {"a": 3}, version=stale)
    assert docs.get("prueba") == ({"a": 2}, 2)
    docs.delete("prueba")


def test_more_than_a_thousand_findings(cloud, container):
    client, auth, uid = _register(container(), "ana")
    rest = documents_from_env().rest
    rest.request("POST", "findings", body=[{
        "user_id": uid, "species": "edulis", "found": True, "lon": -3.8, "lat": 40.8, "finding_date": "2026-10-16",
    } for _ in range(1005)]) if cloud.upstream else [rest.request("POST", "findings", body={
        "user_id": uid, "species": "edulis", "found": True, "lon": -3.8, "lat": 40.8, "finding_date": "2026-10-16",
        "notes": "", "kg": 0}) for _ in range(1005)]
    ids = [p["id"] for p in client.get("/api/findings", headers=auth).get_json()["items"]]
    assert len(ids) == len(set(ids)) == 1005


def test_contact_messages_and_alert_targets(cloud, container):
    from datetime import date
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from send_daily_alerts import load_active_watches_and_tokens

    app = container()
    res = app.test_client().post("/api/contact", json={"email": "eva@example.com", "message": "Hola, una duda"})
    assert res.status_code in (200, 201)
    rows = documents_from_env().rest.request("GET", "contact_messages", {"email": "eq.eva@example.com"})
    assert any(r["metadata_json"]["ticket_id"] == res.get_json()["ticket_id"] for r in rows)

    client, auth, uid = _register(app, "ana")
    _fill_account(client, auth)
    watches, tokens, note = load_active_watches_and_tokens(app.disk / "no-existe.db", date(2026, 10, 18))
    assert note is None and [w["watch_date"] for w in watches if w["user_id"] == uid] == ["2026-10-20"]
    assert [t["token"] for t in tokens[uid]] == ["ExponentPushToken[x]"]


def test_it_refuses_to_start_without_keys(cloud, container, monkeypatch):
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "")
    with pytest.raises(RuntimeError, match="SUPABASE_SERVICE_ROLE_KEY"):
        container()


def test_development_stays_local(container, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    monkeypatch.delenv("BOLETARIA_STORAGE_BACKEND", raising=False)
    app = container()
    assert app.test_client().get("/api/health").get_json()["user_data"] == "local"
    _, _, uid = _register(app, "ana")
    assert (app.disk / "users" / f"{uid}.json").exists()


def test_auth_outage_returns_503_on_login_and_register(cloud, container):
    app = container()
    client, _, _ = _register(app, "ana")
    cloud.down = True
    r_login = client.post("/api/auth/login", json={"email": "ana@example.com", "password": "clave-de-prueba"})
    r_reg = client.post("/api/auth/register", json={"adult": True, "email": "otra@example.com", "password": "clave-de-prueba"})
    cloud.down = False
    assert r_login.status_code == 503 and r_reg.status_code == 503


def test_permit_upload_does_not_leak_orphan_on_conflict(cloud, container):
    app = container()
    _, _, uid = _register(app, "ana")
    docs = app.extensions["account_manager"]._documents
    u_store = app.extensions["account_manager"].get_store(uid)
    real_put = docs.put
    seen = {"n": 0}

    def conflict_once(*args, **kwargs):
        seen["n"] += 1
        if seen["n"] == 1:
            raise DocumentConflict("simulated race")
        return real_put(*args, **kwargs)

    docs.put = conflict_once
    try:
        u_store.add_permit(coto_name="Rascafría", code="R-CONFLICT", document_bytes=PDF, document_filename="p.pdf")
    finally:
        docs.put = real_put
    assert len(cloud.files) == 1


def test_dev_admin_sees_supabase_findings(cloud, container, monkeypatch):
    monkeypatch.setenv("BOLETARIA_ADMIN_KEY", "admin-clave-prueba")
    app = container()
    client, auth, _ = _register(app, "ana")
    assert client.post("/api/findings", json=PIN, headers=auth).status_code == 201
    admin = {"X-Boletaria-Admin-Key": "admin-clave-prueba"}
    users_pins = client.get("/api/dev/users-pins", headers=admin)
    pin_audit = client.get("/api/dev/pin-audit", headers=admin)
    assert users_pins.status_code == 200 and users_pins.get_json()["kpis"]["user_pins_total"] == 1
    assert pin_audit.status_code == 200 and pin_audit.get_json()["summary"]["total"] == 1


def test_supabase_login_recovers_from_stale_local_email_cache(cloud, container):
    app = container()
    auth_store = app.extensions["auth_store"]
    # Seed a stale local SQLite row for the same email with an old non-Supabase user_id
    with auth_store._connect() as conn:
        conn.execute(
            """
            INSERT INTO auth_users (user_id, email, name, password_hash, provider, google_sub, created_at, updated_at)
            VALUES (?, ?, ?, '', 'email', '', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
            """,
            ("usr_stale_local", "ana@example.com", "Ana Local"),
        )
        conn.commit()
    client, auth, uid = _register(app, "ana")
    r_login = client.post("/api/auth/login", json={"email": "ana@example.com", "password": "clave-de-prueba"})
    assert r_login.status_code == 200 and r_login.get_json()["user_id"] == uid
    assert client.get("/api/auth/me", headers=auth).status_code == 200


def test_weather_history_store_supabase_round_trip_and_preservation(cloud, tmp_path):
    from datetime import date, timedelta
    import numpy as np
    from boletus_madrid.weather.open_meteo import DailyWeatherSeries
    from boletus_madrid.weather.store import WeatherHistoryStore

    # Explicit db_path must stay on SQLite even when BOLETARIA_STORAGE_BACKEND=supabase
    local_store = WeatherHistoryStore(tmp_path / "local.db")
    assert local_store.backend == "sqlite"

    # Default WeatherHistoryStore() uses Supabase
    writer = WeatherHistoryStore()
    assert writer.backend == "supabase"

    today = date.today()
    today_iso = today.isoformat()
    start = today - timedelta(days=29)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(40)]
    n = len(dates)

    def _mk_series(precip_val: float, source: str) -> DailyWeatherSeries:
        return DailyWeatherSeries(
            dates=dates,
            precip_mm=np.full(n, precip_val, dtype=np.float64),
            temp_2m_c=np.full(n, 11.5, dtype=np.float64),
            soil_temp_c=np.full(n, 12.0, dtype=np.float64),
            soil_moisture=np.full(n, 0.28, dtype=np.float64),
            wind_kmh=np.full(n, 8.0, dtype=np.float64),
            et0_mm=np.full(n, 1.7, dtype=np.float64),
            ref_elevation_m=1159.0,
            source=source,
            temp_min_c=np.full(n, 5.5, dtype=np.float64),
        )

    # 1) Upsert AEMET-fused observed + forecast series & snapshots
    up_n = writer.upsert_series("guadarrama_lozoya", _mk_series(14.0, "aemet+open-meteo-live"), today_iso=today_iso)
    assert up_n == n
    assert writer.has_forecast_snapshot_today("guadarrama_lozoya", today_iso) is True
    assert writer.has_forecast_snapshot_today("guadarrama_lozoya", (today - timedelta(days=1)).isoformat()) is False

    # 2) Non-AEMET upsert must NOT overwrite observed past AEMET days, while updating future forecast days
    writer.upsert_series("guadarrama_lozoya", _mk_series(2.0, "open-meteo-live"), today_iso=today_iso)

    # Brand-new store instance simulates a fresh Cloud Run container
    reader = WeatherHistoryStore()
    loaded = reader.load_series("guadarrama_lozoya", dates[0], dates[-1])
    assert loaded is not None and loaded.dates == dates
    past_idx = dates.index((today - timedelta(days=1)).isoformat())
    fc_idx = dates.index((today + timedelta(days=2)).isoformat())
    assert loaded.precip_mm[past_idx] == pytest.approx(14.0)
    assert loaded.precip_mm[fc_idx] == pytest.approx(2.0)

    # 3) Calendar drift history: multi-day upsert, cache hit, and cache invalidation on write
    t_iso = (today + timedelta(days=3)).isoformat()
    d_m2 = (today - timedelta(days=2)).isoformat()
    d_m1 = (today - timedelta(days=1)).isoformat()
    assert writer.upsert_calendar_forecasts("guadarrama_lozoya", "edulis", d_m2, [{"target_date": t_iso, "suitability_pct": 42.0, "uncertainty_pct": 9.5, "confidence_level": "media"}]) == 1
    assert writer.upsert_calendar_forecasts("guadarrama_lozoya", "edulis", d_m1, [{"target_date": t_iso, "suitability_pct": 55.0, "uncertainty_pct": 6.0, "confidence_level": "media"}]) == 1

    calls_before = cloud.calls
    hist1 = reader.load_calendar_forecast_history("guadarrama_lozoya", "edulis", [t_iso], as_of_date=today_iso)
    assert [p["suitability_pct"] for p in hist1[t_iso]] == [42.0, 55.0]
    calls_after_first = cloud.calls
    assert calls_after_first > calls_before
    # Second identical read hits short in-memory TTL cache (0 extra PostgREST calls)
    hist2 = reader.load_calendar_forecast_history("guadarrama_lozoya", "edulis", [t_iso], as_of_date=today_iso)
    assert hist2 == hist1 and cloud.calls == calls_after_first

    # Writing through the same store invalidates its cache immediately
    assert reader.upsert_calendar_forecasts("guadarrama_lozoya", "edulis", today_iso, [{"target_date": t_iso, "suitability_pct": 63.0, "uncertainty_pct": 4.0, "confidence_level": "alta"}]) == 1
    hist3 = reader.load_calendar_forecast_history("guadarrama_lozoya", "edulis", [t_iso], as_of_date=today_iso)
    assert [p["suitability_pct"] for p in hist3[t_iso]] == [42.0, 55.0, 63.0]

    # 4) Shadow predictions join app_pct from calendar_forecast_history & persist across instances
    row = {"date": t_iso, "score": 0.61, "better_than_pct": 78.5}
    assert writer.upsert_shadow_predictions("shadow-v1", "guadarrama_lozoya", today_iso, {"edulis": [row], "aereus": [row]}) == 2
    sh_rows = reader.load_shadow_predictions("guadarrama_lozoya", model_id="shadow-v1", issued_date=today_iso)
    by_sp = {r["species"]: r for r in sh_rows}
    assert by_sp["edulis"]["app_pct"] == pytest.approx(63.0)
    assert by_sp["aereus"]["app_pct"] is None

    # 5) Stats summary works on Supabase
    stats = reader.get_stats()
    assert stats["backend"] == "supabase" and stats["forecast_snapshot_rows"] >= 10
    assert stats["zones"][0]["zone_id"] == "guadarrama_lozoya" and stats["zones"][0]["total_days"] == n


def test_calendar_evolution_drift_survives_new_cloud_run_container(cloud, container):
    from datetime import date, timedelta
    import numpy as np
    from boletus_madrid.weather.open_meteo import DailyWeatherSeries
    from boletus_madrid.weather.store import WeatherHistoryStore

    today = date.today()
    today_iso = today.isoformat()
    start = today - timedelta(days=34)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(46)]
    n = len(dates)

    # Simulate Cloud Run Job populating Supabase with observed + 11d forecast + multi-day calendar drift
    job_store = WeatherHistoryStore()
    series = DailyWeatherSeries(
        dates=dates,
        precip_mm=np.full(n, 4.0, dtype=np.float64),
        temp_2m_c=np.full(n, 12.0, dtype=np.float64),
        soil_temp_c=np.full(n, 12.5, dtype=np.float64),
        soil_moisture=np.full(n, 0.30, dtype=np.float64),
        wind_kmh=np.full(n, 7.0, dtype=np.float64),
        et0_mm=np.full(n, 1.5, dtype=np.float64),
        ref_elevation_m=1159.0,
        source="aemet+open-meteo-live",
        temp_min_c=np.full(n, 6.0, dtype=np.float64),
    )
    job_store.upsert_series("guadarrama_lozoya", series, today_iso=today_iso)
    target_day = (today + timedelta(days=1)).isoformat() if (today + timedelta(days=1)).month == today.month else today_iso
    job_store.upsert_calendar_forecasts(
        "guadarrama_lozoya",
        "edulis",
        (today - timedelta(days=2)).isoformat(),
        [{"target_date": target_day, "suitability_pct": 48.0, "uncertainty_pct": 8.0, "confidence_level": "media"}],
    )
    job_store.upsert_calendar_forecasts(
        "guadarrama_lozoya",
        "edulis",
        (today - timedelta(days=1)).isoformat(),
        [{"target_date": target_day, "suitability_pct": 54.0, "uncertainty_pct": 5.0, "confidence_level": "alta"}],
    )

    # Start a brand-new Cloud Run container (fresh ephemeral disk) and query /api/account/calendar
    app = container()
    client, auth, _ = _register(app, "ana")
    assert client.post("/api/account/profile", json={"plan": "Pro Recolector"}, headers=auth).status_code == 200
    resp = client.get(
        f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={today.year}&month={today.month}&live=true",
        headers=auth,
    )
    assert resp.status_code == 200
    payload = resp.get_json()
    drift = payload["forecast_drift"]
    assert drift["available"] is True and drift["has_history"] is True
    tgt = next(t for t in drift["targets"] if t["target_date"] == target_day)
    issued_dates = [p["issued_date"] for p in tgt["points"]]
    assert (today - timedelta(days=2)).isoformat() in issued_dates
    assert (today - timedelta(days=1)).isoformat() in issued_dates
    assert today_iso in issued_dates

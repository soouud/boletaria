"""Tests for multi-user JWT auth, tenant isolation, push watches, media storage, and Universal Links."""

import io
import json
import os
import sqlite3
import time
import urllib.request

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.account.store import MultiUserAccountManager
from boletus_madrid.api.server import create_app
from boletus_madrid.auth import AuthStore, issue_jwt
from boletus_madrid.auth.service import get_privileged_access
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.storage import MediaStorage, MediaStorageError


def _make_app_client(tmp_path):
    os.environ.setdefault("BOLETARIA_INVITE_ONLY", "0")
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    findings_store = FindingsStore(db_path=tmp_path / "findings.db")
    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=findings_store)
    account_store = AccountStore(account_path=tmp_path / "user_account.json")
    account_manager = MultiUserAccountManager(default_store=account_store, users_dir=tmp_path / "users")
    auth_store = AuthStore(db_path=tmp_path / "auth.db")
    app = create_app(
        engine=engine,
        findings_store=findings_store,
        account_store=account_store,
        account_manager=account_manager,
        auth_store=auth_store,
    )
    return app.test_client(), auth_store, account_manager, findings_store


def _auth_hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_email_auth_lifecycle_and_jwt_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "unit-test-secret-key-2026")
    client, auth_store, _, _ = _make_app_client(tmp_path)

    # /api/auth/me requires a valid Bearer JWT
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=_auth_hdr("not.a.valid.jwt")).status_code == 401

    # Register with short password fails
    r_bad_pw = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "ana@boletaria.es", "password": "123", "name": "Ana"},
    )
    assert r_bad_pw.status_code == 400

    # Register succeeds
    r_reg = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "Ana@Boletaria.es", "password": "super-secret-password", "name": "Ana Sierra"},
    )
    assert r_reg.status_code == 201
    reg = r_reg.get_json()
    assert reg["token_type"] == "bearer"
    assert reg["access_token"]
    assert reg["user_id"].startswith("usr_")
    assert reg["account"]["user"]["email"] == "ana@boletaria.es"
    assert reg["account"]["user"]["signed_in"] is True

    # Duplicate email returns 409
    r_dup = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "ana@boletaria.es", "password": "another-password"},
    )
    assert r_dup.status_code == 409

    # Wrong password returns 401
    r_wrong = client.post(
        "/api/auth/login",
        json={"email": "ana@boletaria.es", "password": "wrong-password"},
    )
    assert r_wrong.status_code == 401

    # Valid login returns token and account
    r_login = client.post(
        "/api/auth/login",
        json={"email": "ana@boletaria.es", "password": "super-secret-password"},
    )
    assert r_login.status_code == 200
    login_data = r_login.get_json()
    token = login_data["access_token"]
    assert login_data["user_id"] == reg["user_id"]

    # /api/auth/me succeeds with valid Bearer token
    r_me = client.get("/api/auth/me", headers=_auth_hdr(token))
    assert r_me.status_code == 200
    me = r_me.get_json()
    assert me["user_id"] == reg["user_id"]
    assert me["email"] == "ana@boletaria.es"
    assert me["name"] == "Ana Sierra"
    assert me["provider"] == "email"
    assert me["account"]["user"]["email"] == "ana@boletaria.es"

    # Expired token is rejected
    expired_token = issue_jwt(
        {"sub": reg["user_id"], "exp": int(time.time()) - 10, "iat": int(time.time()) - 100},
        secret="unit-test-secret-key-2026",
    )
    assert client.get("/api/auth/me", headers=_auth_hdr(expired_token)).status_code == 401

    # Supabase JWT verification when SUPABASE_JWT_SECRET is set
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "supabase-shared-hs256-secret")
    supa_token = issue_jwt(
        {"sub": "supa-user-999", "email": "supa@boletaria.es", "name": "Supa User"},
        secret="supabase-shared-hs256-secret",
    )
    r_supa_me = client.get("/api/auth/me", headers=_auth_hdr(supa_token))
    assert r_supa_me.status_code == 200
    assert r_supa_me.get_json()["user_id"] == "supa-user-999"
    assert r_supa_me.get_json()["provider"] == "supabase"


def test_google_auth_dev_fallback_prod_guard_and_tokeninfo(tmp_path, monkeypatch):
    client, _, _, _ = _make_app_client(tmp_path)

    # Dev fallback works when BOLETARIA_ENV != production
    monkeypatch.setenv("BOLETARIA_ENV", "development")
    r_dev = client.post(
        "/api/auth/google",
        json={"adult": True, "email": "carlos.google@gmail.com", "name": "Carlos Guadarrama"},
    )
    assert r_dev.status_code == 200
    dev_data = r_dev.get_json()
    assert dev_data["token_type"] == "bearer"
    assert dev_data["access_token"]
    assert dev_data["account"]["user"]["email"] == "carlos.google@gmail.com"

    # Production requires verified id_token
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "unit-test-secret-key-2026")
    r_prod_no_token = client.post(
        "/api/auth/google",
        json={"email": "carlos.google@gmail.com", "name": "Carlos"},
    )
    assert r_prod_no_token.status_code == 401

    # Mock Google tokeninfo response for real id_token verification
    class _FakeResp:
        def __init__(self, body: dict):
            self._raw = json.dumps(body).encode("utf-8")

        def read(self):
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setenv("BOLETARIA_GOOGLE_CLIENT_ID", "boletaria-ios-client-id")

    def _fake_urlopen(req, timeout=8):
        return _FakeResp({
            "sub": "google-sub-12345",
            "email": "lucia.google@gmail.com",
            "email_verified": "true",
            "name": "Lucía Pinares",
            "aud": "boletaria-ios-client-id",
            "exp": str(int(time.time()) + 3600),
        })

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    r_verified = client.post("/api/auth/google", json={"adult": True, "id_token": "mock-google-id-token"})
    assert r_verified.status_code == 200
    v_data = r_verified.get_json()
    assert v_data["account"]["user"]["email"] == "lucia.google@gmail.com"
    assert v_data["account"]["user"]["name"] == "Lucía Pinares"

    # Wrong audience must be rejected with 401
    monkeypatch.setenv("BOLETARIA_GOOGLE_CLIENT_ID", "different-client-id")
    r_bad_aud = client.post("/api/auth/google", json={"id_token": "mock-google-id-token"})
    assert r_bad_aud.status_code == 401


def test_multitenant_isolation_findings_zones_permits_and_account_deletion(tmp_path):
    client, auth_store, acc_manager, findings_store = _make_app_client(tmp_path)

    # Register User A and User B
    reg_a = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "usera@boletaria.es", "password": "passwordA1", "name": "Usuario A"},
    ).get_json()
    reg_b = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "userb@boletaria.es", "password": "passwordB1", "name": "Usuario B"},
    ).get_json()
    tok_a, uid_a = reg_a["access_token"], reg_a["user_id"]
    tok_b, uid_b = reg_b["access_token"], reg_b["user_id"]
    assert uid_a != uid_b

    # User A creates a finding, a custom zone, and a permit with an attached PDF
    r_find_a = client.post(
        "/api/findings",
        headers=_auth_hdr(tok_a),
        json={"species": "edulis", "lon": -3.84, "lat": 40.89, "date": "2026-10-18", "found": True, "notes": "Setal secreto A"},
    )
    assert r_find_a.status_code == 201
    fid_a = r_find_a.get_json()["id"]

    r_cz_a = client.post(
        "/api/account/custom-zones",
        headers=_auth_hdr(tok_a),
        json={"name": "Rodal Secreto A", "center_lon": -3.84, "center_lat": 40.89, "radius_km": 1.2},
    )
    assert r_cz_a.status_code == 201
    cz_a_id = r_cz_a.get_json()["custom_zone"]["id"]

    r_perm_a = client.post(
        "/api/account/permits",
        headers=_auth_hdr(tok_a),
        data={
            "coto_name": "Coto Privado A",
            "code": "PERM-A-01",
            "document": (io.BytesIO(b"%PDF-1.4 dummy-permit-a"), "permiso_a.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r_perm_a.status_code == 201
    perm_a_id = r_perm_a.get_json()["permit"]["id"]

    # User A registers a push token and calendar watch
    assert client.post(
        "/api/notifications/register",
        headers=_auth_hdr(tok_a),
        json={"token": "ExponentPushToken[userA]", "platform": "ios", "prefs": {"daily_alerts": True}},
    ).status_code == 200
    assert client.post(
        "/api/notifications/watches",
        headers=_auth_hdr(tok_a),
        json={"date": "2026-10-20", "zone_id": "guadarrama_lozoya", "species": "edulis", "label": "Salida A"},
    ).status_code == 201

    # User B adds their own finding to ensure deleting A does not affect B
    r_find_b = client.post(
        "/api/findings",
        headers=_auth_hdr(tok_b),
        json={"species": "pinophilus", "lon": -3.85, "lat": 40.90, "date": "2026-10-19", "found": True, "notes": "Setal B"},
    )
    assert r_find_b.status_code == 201
    fid_b = r_find_b.get_json()["id"]

    # ISOLATION CHECKS: User B cannot see, edit, or delete User A's data
    list_b = client.get("/api/findings", headers=_auth_hdr(tok_b)).get_json()["items"]
    assert [item["id"] for item in list_b] == [fid_b]

    list_a = client.get("/api/findings", headers=_auth_hdr(tok_a)).get_json()["items"]
    assert [item["id"] for item in list_a] == [fid_a]

    # Default unauthenticated user sees neither A's nor B's findings
    anon_client = client.application.test_client()
    assert anon_client.get("/api/findings").get_json()["items"] == []

    # User B cannot update or delete User A's finding
    assert client.patch(f"/api/findings/{fid_a}", headers=_auth_hdr(tok_b), json={"species": "aereus"}).status_code == 404
    assert client.delete(f"/api/findings/{fid_a}", headers=_auth_hdr(tok_b)).status_code == 404

    # User B cannot see or delete User A's custom zone or permit doc
    assert client.get("/api/account/custom-zones", headers=_auth_hdr(tok_b)).get_json()["custom_zones"] == []
    assert client.delete(f"/api/account/custom-zones/{cz_a_id}", headers=_auth_hdr(tok_b)).status_code == 404
    assert client.get(f"/api/account/permits/{perm_a_id}/document", headers=_auth_hdr(tok_b)).status_code == 404

    # User B cannot see User A's calendar watches
    assert client.get("/api/notifications/watches", headers=_auth_hdr(tok_b)).get_json()["watches"] == []

    # User A can access their own permit document and isolated account file exists on disk
    assert client.get(f"/api/account/permits/{perm_a_id}/document", headers=_auth_hdr(tok_a)).status_code == 200
    acct_file_a = acc_manager.user_account_path(uid_a)
    assets_dir_a = acc_manager.user_assets_dir(uid_a)
    assert acct_file_a.exists()
    assert assets_dir_a.exists()

    # ACCOUNT DELETION: DELETE /api/auth/account wipes all of User A's data cleanly
    r_del_a = client.delete("/api/auth/account", headers=_auth_hdr(tok_a))
    assert r_del_a.status_code == 200
    assert r_del_a.get_json() == {"deleted": True, "user_id": uid_a}

    # User A's token is now rejected, DB records and disk files are gone
    assert client.get("/api/auth/me", headers=_auth_hdr(tok_a)).status_code == 401
    assert auth_store.get_user_by_id(uid_a) is None
    assert auth_store.list_push_tokens(uid_a) == []
    assert auth_store.list_watches(uid_a) == []
    assert findings_store.list_findings(user_id=uid_a) == []
    assert not acct_file_a.exists()
    assert not assets_dir_a.exists()

    # User B's account and findings are completely intact
    assert client.get("/api/auth/me", headers=_auth_hdr(tok_b)).status_code == 200
    assert [item["id"] for item in client.get("/api/findings", headers=_auth_hdr(tok_b)).get_json()["items"]] == [fid_b]


def test_push_tokens_calendar_watches_and_env_guards(tmp_path, monkeypatch):
    client, auth_store, _, _ = _make_app_client(tmp_path)

    reg = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "watches@boletaria.es", "password": "password123", "name": "Watcher"},
    ).get_json()
    tok, uid = reg["access_token"], reg["user_id"]

    # Register & upsert push token
    r_p1 = client.post(
        "/api/notifications/register",
        headers=_auth_hdr(tok),
        json={"token": "ExponentPushToken[abc]", "platform": "ios", "prefs": {"daily_alerts": True}},
    )
    assert r_p1.status_code == 200
    assert r_p1.get_json()["registered"] is True

    r_p2 = client.post(
        "/api/notifications/register",
        headers=_auth_hdr(tok),
        json={"token": "ExponentPushToken[abc]", "platform": "ios", "prefs": {"daily_alerts": False}},
    )
    assert r_p2.status_code == 200
    tokens = auth_store.list_push_tokens(uid)
    assert len(tokens) == 1
    assert tokens[0]["prefs"] == {"daily_alerts": False}

    # Calendar watches CRUD
    r_w1 = client.post(
        "/api/notifications/watches",
        headers=_auth_hdr(tok),
        json={"date": "2026-10-25", "zone_id": "guadarrama_lozoya", "species": "edulis", "label": "Rascafría"},
    )
    assert r_w1.status_code == 201
    w1 = r_w1.get_json()
    assert w1["watch"]["date"] == "2026-10-25"
    assert len(w1["watches"]) == 1

    r_list = client.get("/api/notifications/watches", headers=_auth_hdr(tok))
    assert r_list.status_code == 200
    assert len(r_list.get_json()["watches"]) == 1

    r_del = client.delete("/api/notifications/watches/2026-10-25", headers=_auth_hdr(tok))
    assert r_del.status_code == 200
    assert r_del.get_json()["deleted"] is True
    assert r_del.get_json()["watches"] == []

    # BOLETARIA_LOCK_PLAN_SWITCH=true ignores client plan updates unless admin key is present
    monkeypatch.setenv("BOLETARIA_LOCK_PLAN_SWITCH", "true")
    monkeypatch.setenv("BOLETARIA_ADMIN_KEY", "adm-secret-42")
    r_prof_locked = client.post(
        "/api/account/profile",
        headers=_auth_hdr(tok),
        json={"plan": "Pro+ Guía & Avanzado", "name": "Watcher Nuevo"},
    )
    assert r_prof_locked.status_code == 200
    prof_locked = r_prof_locked.get_json()
    assert prof_locked["user"]["name"] == "Watcher Nuevo"
    assert prof_locked["user"]["plan"] == "Beta · Recolector+"

    r_prof_admin = client.post(
        "/api/account/profile",
        headers={**_auth_hdr(tok), "X-Boletaria-Admin-Key": "adm-secret-42"},
        json={"plan": "Pro+ Guía & Avanzado"},
    )
    assert r_prof_admin.status_code == 200
    assert r_prof_admin.get_json()["user"]["plan"] == "Pro+ Guía & Avanzado"

    # BOLETARIA_REQUIRE_AUTH=true rejects unauthenticated account/findings requests
    monkeypatch.setenv("BOLETARIA_REQUIRE_AUTH", "true")
    anon_client = client.application.test_client()
    assert anon_client.get("/api/account").status_code == 401
    assert anon_client.get("/api/findings").status_code == 401
    r_authed_acc = anon_client.get("/api/account", headers=_auth_hdr(tok))
    assert r_authed_acc.status_code == 200
    assert r_authed_acc.get_json()["access"]["plan_locked"] is True


def test_well_known_universal_links_and_cors_patch(tmp_path, monkeypatch):
    monkeypatch.setenv("TEAM_ID", "ABCDE12345")
    monkeypatch.setenv("BOLETARIA_ANDROID_SHA256", "AA:BB:CC:DD, 11:22:33:44")
    client, _, _, _ = _make_app_client(tmp_path)

    r_aasa = client.get("/.well-known/apple-app-site-association")
    assert r_aasa.status_code == 200
    assert r_aasa.mimetype == "application/json"
    aasa = r_aasa.get_json()
    detail = aasa["applinks"]["details"][0]
    assert "ABCDE12345.es.boletaria.app" in detail["appIDs"]
    assert detail["paths"] == ["/studio*", "/mapa*"]

    r_android = client.get("/.well-known/assetlinks.json")
    assert r_android.status_code == 200
    assert r_android.mimetype == "application/json"
    links = r_android.get_json()
    assert links[0]["target"]["package_name"] == "es.boletaria.app"
    assert links[0]["target"]["sha256_cert_fingerprints"] == ["AA:BB:CC:DD", "11:22:33:44"]

    # CORS preflight and responses include PATCH
    r_opt = client.options("/api/findings/1")
    assert "PATCH" in r_opt.headers.get("Access-Control-Allow-Methods", "")
    assert "PATCH" in r_aasa.headers.get("Access-Control-Allow-Methods", "")


def test_findings_legacy_migration_and_media_storage(tmp_path, monkeypatch):
    # Legacy SQLite DB without user_id column must migrate cleanly with default 'default'
    legacy_db = tmp_path / "legacy_findings.db"
    with sqlite3.connect(str(legacy_db)) as conn:
        conn.execute(
            """
            CREATE TABLE findings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                species TEXT NOT NULL,
                found INTEGER NOT NULL,
                lon REAL NOT NULL,
                lat REAL NOT NULL,
                date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                kg REAL DEFAULT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO findings (species, found, lon, lat, date, notes, kg, created_at)
            VALUES ('edulis', 1, -3.84, 40.89, '2026-10-15', 'legacy row', 1.2, '2026-10-15T10:00:00Z')
            """
        )
        conn.commit()

    fstore = FindingsStore(db_path=legacy_db)
    assert fstore.count_findings() == 1
    assert fstore.list_findings()[0]["user_id"] == "default"
    assert fstore.count_findings(user_id="usr_other") == 0

    # Local MediaStorage CRUD + traversal guard
    storage = MediaStorage(backend="local", local_root=tmp_path / "media")
    put_res = storage.put_bytes("permits/u1/doc.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    assert put_res["backend"] == "local"
    assert storage.exists("permits/u1/doc.pdf") is True
    assert storage.get_bytes("permits/u1/doc.pdf") == b"%PDF-1.4 test"
    signed_local = storage.get_signed_url("permits/u1/doc.pdf", expires_in=600)
    assert signed_local.startswith("/media/permits/u1/doc.pdf?")
    assert storage.delete("permits/u1/doc.pdf") is True
    assert storage.get_bytes("permits/u1/doc.pdf") is None

    with pytest.raises(ValueError):
        storage.put_bytes("../escape.txt", b"nope")

    # Supabase backend misconfiguration error & mocked upload + signed URL
    supa_bad = MediaStorage(backend="supabase", supabase_url="", supabase_key="", supabase_bucket="")
    with pytest.raises(MediaStorageError):
        supa_bad.put_bytes("a.jpg", b"123")

    class _MockHTTPResp:
        def __init__(self, body: bytes):
            self._body = body

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    seen_urls = []

    def _mock_urlopen(req, timeout=15):
        seen_urls.append((req.get_method(), req.full_url))
        if "/object/sign/" in req.full_url:
            return _MockHTTPResp(json.dumps({"signedURL": "/object/sign/boletaria-media/u1/pic.jpg?token=xyz"}).encode())
        return _MockHTTPResp(b'{"Key":"boletaria-media/u1/pic.jpg"}')

    monkeypatch.setattr(urllib.request, "urlopen", _mock_urlopen)
    supa = MediaStorage(
        backend="supabase",
        supabase_url="https://demo.supabase.co",
        supabase_key="service-role-secret",
        supabase_bucket="boletaria-media",
    )
    up = supa.put_bytes("u1/pic.jpg", b"\xff\xd8\xff", content_type="image/jpeg")
    assert up["backend"] == "supabase"
    url = supa.get_signed_url("u1/pic.jpg", expires_in=300)
    assert url == "https://demo.supabase.co/storage/v1/object/sign/boletaria-media/u1/pic.jpg?token=xyz"
    assert any("/storage/v1/object/boletaria-media/u1/pic.jpg" in u for _, u in seen_urls)


def test_cookie_jwt_bridge_and_confidential_allowlist_access(tmp_path, monkeypatch):
    # 1) Unit checks for get_privileged_access helper
    monkeypatch.delenv("BOLETARIA_PRIVILEGED_EMAILS", raising=False)
    monkeypatch.delenv("BOLETARIA_INVESTORS_EMAILS", raising=False)
    monkeypatch.delenv("BOLETARIA_TECH_EMAILS", raising=False)
    assert get_privileged_access(None) == {"can_view_investors": False, "can_view_technology": False}
    assert get_privileged_access("   ") == {"can_view_investors": False, "can_view_technology": False}
    assert get_privileged_access("  ACORROCHANON@GMAIL.COM ") == {
        "can_view_investors": True,
        "can_view_technology": True,
    }
    assert get_privileged_access("otro@boletaria.es") == {
        "can_view_investors": False,
        "can_view_technology": False,
    }

    monkeypatch.setenv("BOLETARIA_INVESTORS_EMAILS", "vc@fund.es, partner@fund.es")
    monkeypatch.setenv("BOLETARIA_TECH_EMAILS", "cto@boletaria.es")
    assert get_privileged_access("vc@fund.es") == {"can_view_investors": True, "can_view_technology": False}
    assert get_privileged_access("cto@boletaria.es") == {"can_view_investors": False, "can_view_technology": True}
    assert get_privileged_access("acorrochanon@gmail.com") == {"can_view_investors": True, "can_view_technology": True}

    # 2) Cookie + JWT bridge & confidential routes end-to-end
    client, _, _, _ = _make_app_client(tmp_path)
    app = client.application

    # Anonymous cannot view /negocio, /ayuda/modelo, or confidential PDFs
    assert client.get("/negocio").status_code == 403
    assert client.get("/ayuda/modelo").status_code == 403
    assert client.get("/static/docs/boletaria_plan_negocio.pdf").status_code == 403
    assert client.get("/static/docs/boletaria_dosier_tecnologia.pdf").status_code == 403

    # Register investor-only user -> sets boletaria_token cookie automatically
    inv_client = app.test_client()
    r_inv = inv_client.post(
        "/api/auth/register",
        json={"adult": True, "email": "vc@fund.es", "password": "password123", "name": "VC Partner"},
    )
    assert r_inv.status_code == 201
    set_cookie_hdr = r_inv.headers.get("Set-Cookie", "")
    assert "boletaria_token=" in set_cookie_hdr
    assert "HttpOnly" in set_cookie_hdr
    assert "SameSite=Lax" in set_cookie_hdr

    # Cookie alone works on /api/auth/me, /api/account, /negocio, and investor PDF, while /ayuda/modelo is 403
    r_me_cookie = inv_client.get("/api/auth/me")
    assert r_me_cookie.status_code == 200
    assert r_me_cookie.get_json()["email"] == "vc@fund.es"
    assert r_me_cookie.get_json()["access"] == {
        "can_view_investors": True,
        "can_view_technology": False,
        "plan_locked": False,
    }
    assert inv_client.get("/api/account").get_json()["access"]["can_view_investors"] is True
    assert inv_client.get("/negocio").status_code == 200
    assert inv_client.get("/static/docs/boletaria_plan_negocio.pdf").status_code == 404
    assert inv_client.get("/ayuda/modelo").status_code == 403
    assert inv_client.get("/static/docs/boletaria_dosier_tecnologia.pdf").status_code == 403

    # Logout clears boletaria_token cookie and immediately revokes access
    r_logout = inv_client.post("/api/account/logout")
    assert r_logout.status_code == 200
    assert "boletaria_token=" in r_logout.headers.get("Set-Cookie", "")
    assert inv_client.get("/api/auth/me").status_code == 401
    assert inv_client.get("/negocio").status_code == 403

    # Tech-only user via Google login (dev mode) sets cookie & unlocks /ayuda/modelo only
    monkeypatch.setenv("BOLETARIA_ENV", "development")
    tech_client = app.test_client()
    r_tech = tech_client.post(
        "/api/auth/google",
        json={"adult": True, "email": "cto@boletaria.es", "name": "CTO"},
    )
    assert r_tech.status_code == 200
    assert "boletaria_token=" in r_tech.headers.get("Set-Cookie", "")
    assert tech_client.get("/ayuda/modelo").status_code == 200
    assert tech_client.get("/static/docs/boletaria_dosier_tecnologia.pdf").status_code == 200
    assert tech_client.get("/negocio").status_code == 403
    assert tech_client.get("/static/docs/boletaria_plan_negocio.pdf").status_code == 403

    # DELETE /api/auth/account clears cookie and revokes access
    r_del = tech_client.delete("/api/auth/account")
    assert r_del.status_code == 200
    assert tech_client.get("/ayuda/modelo").status_code == 403
    assert tech_client.get("/api/auth/me").status_code == 401

    # Production mode marks cookie Secure
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "unit-test-secret-key-2026")
    prod_client = app.test_client()
    r_prod_reg = prod_client.post(
        "/api/auth/register",
        json={"adult": True, "email": "acorrochanon@gmail.com", "password": "password123", "name": "Founder"},
    )
    assert r_prod_reg.status_code == 201
    assert "Secure" in r_prod_reg.headers.get("Set-Cookie", "")
    founder_tok = r_prod_reg.get_json()["access_token"]
    # Bearer header works independently of cookies
    bearer_only = app.test_client()
    assert bearer_only.get("/negocio", headers=_auth_hdr(founder_tok)).status_code == 200
    assert bearer_only.get("/ayuda/modelo", headers=_auth_hdr(founder_tok)).status_code == 200
    assert bearer_only.get("/static/docs/boletaria_dosier_tecnologia.pdf", headers=_auth_hdr(founder_tok)).status_code == 200
    assert bearer_only.get("/static/docs/boletaria_plan_negocio.pdf", headers=_auth_hdr(founder_tok)).status_code == 404


def test_invite_only_registration_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "invite-test-secret-2026")
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_CODES", "BOLETARIA-BETA-2027")
    client, _, _, _ = _make_app_client(tmp_path)

    # Without invite code: blocked
    inv_no_code = client.get("/api/auth/invite").get_json()
    assert inv_no_code["invite_only"] is True
    assert inv_no_code["valid"] is False
    r_blocked = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "newuser@example.com", "password": "password123", "name": "Nuevo"},
    )
    assert r_blocked.status_code == 403

    r_google_blocked = client.post(
        "/api/auth/google",
        json={"email": "stranger@gmail.com"},
    )
    assert r_google_blocked.status_code == 403

    # With valid invite code: allowed
    inv_valid = client.get("/api/auth/invite?code=BOLETARIA-BETA-2027").get_json()
    assert inv_valid["invite_only"] is True
    assert inv_valid["valid"] is True
    r_ok = client.post(
        "/api/auth/register",
        json={"adult": True,
            "email": "invited@example.com",
            "password": "password123",
            "name": "Invitado",
            "invite_code": "BOLETARIA-BETA-2027",
        },
    )
    assert r_ok.status_code == 201


def test_supabase_auth_backend_headers_and_cold_start(tmp_path, monkeypatch):
    # Verify opaque sb_secret_ keys do NOT send Authorization: Bearer (Supabase gateway rule)
    store = AuthStore(
        db_path=tmp_path / "auth.db",
        jwt_secret="test-secret-supa",
        supabase_url="https://demo.supabase.co",
        supabase_service_key="sb_secret_demo_key_123",
        auth_backend="supabase",
    )
    assert store.backend_name == "supabase"
    hdrs = store._supabase_headers()
    assert hdrs["apikey"] == "sb_secret_demo_key_123"
    assert "Authorization" not in hdrs

    # Legacy JWT service_role keys send both apikey and Authorization: Bearer
    legacy_store = AuthStore(
        db_path=tmp_path / "auth_legacy.db",
        jwt_secret="test-secret-supa",
        supabase_url="https://demo.supabase.co",
        supabase_service_key="eyJhbGciOiJIUzI1NiJ9.payload.sig",
        auth_backend="supabase",
    )
    legacy_hdrs = legacy_store._supabase_headers()
    assert legacy_hdrs["apikey"] == "eyJhbGciOiJIUzI1NiJ9.payload.sig"
    assert legacy_hdrs["Authorization"] == "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"

    # Mock Supabase Auth REST API for register, login, and cold-start get_user_by_id
    supa_uid = "11111111-2222-3333-4444-555555555555"
    remote_users = {}

    def fake_request(method, path, body=None):
        if method == "POST" and path == "/auth/v1/admin/users":
            email = body["email"]
            if any(u["email"] == email for u in remote_users.values()):
                return 422, {"error_code": "email_exists", "msg": "User already registered"}
            rec = {
                "id": supa_uid,
                "email": email,
                "user_metadata": body.get("user_metadata") or {},
                "app_metadata": body.get("app_metadata") or {"provider": "email"},
                "created_at": "2026-12-19T17:00:00Z",
                "updated_at": "2026-12-19T17:00:00Z",
            }
            remote_users[supa_uid] = rec
            return 200, rec
        if method == "POST" and path == "/auth/v1/token?grant_type=password":
            if body["email"] == "acorrochanon@gmail.com" and body["password"] == "correct-pass":
                return 200, {"access_token": "supa-tok", "user": remote_users[supa_uid]}
            return 400, {"error": "invalid_grant"}
        if method == "GET" and path == f"/auth/v1/admin/users/{supa_uid}":
            return (200, remote_users[supa_uid]) if supa_uid in remote_users else (404, {})
        return 404, {}

    monkeypatch.setattr(store, "_supabase_request", fake_request)

    reg = store.register_email("acorrochanon@gmail.com", "correct-pass", name="Alejandro")
    assert reg["user_id"] == supa_uid
    assert reg["email"] == "acorrochanon@gmail.com"

    logged = store.login_email("acorrochanon@gmail.com", "correct-pass")
    assert logged["user_id"] == supa_uid

    # Simulate Cloud Run cold start: wipe local SQLite cache and verify get_user_by_id recovers from Supabase
    cold_store = AuthStore(
        db_path=tmp_path / "fresh_cold_start.db",
        jwt_secret="test-secret-supa",
        supabase_url="https://demo.supabase.co",
        supabase_service_key="sb_secret_demo_key_123",
        auth_backend="supabase",
    )
    monkeypatch.setattr(cold_store, "_supabase_request", fake_request)
    recovered = cold_store.get_user_by_id(supa_uid)
    assert recovered is not None
    assert recovered["email"] == "acorrochanon@gmail.com"
    assert recovered["name"] == "Alejandro"



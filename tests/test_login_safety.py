"""Session key in production and password guessing."""

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.auth import AuthStore
from boletus_madrid.auth.service import DEFAULT_DEV_JWT_SECRET, LoginThrottle, issue_jwt


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "solo-para-pruebas")
    app = create_app(account_path=tmp_path / "account.json", auth_store=AuthStore(db_path=tmp_path / "auth.db"))
    return app.test_client()


@pytest.mark.parametrize("env", [{"BOLETARIA_ENV": "production"}, {"K_SERVICE": "boletaria-api"}])
@pytest.mark.parametrize("secret", [None, DEFAULT_DEV_JWT_SECRET])
def test_production_does_not_start_with_the_test_key(tmp_path, monkeypatch, env, secret):
    for name in ("BOLETARIA_ENV", "K_SERVICE", "BOLETARIA_JWT_SECRET"):
        monkeypatch.delenv(name, raising=False)
    for name, value in {**env, **({"BOLETARIA_JWT_SECRET": secret} if secret else {})}.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match="BOLETARIA_JWT_SECRET"):
        create_app(account_path=tmp_path / "account.json")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "una-clave-propia")
    assert issue_jwt({"sub": "x"})


def _login(client, password, email="ana@example.com", address="203.0.113.7"):
    return client.post("/api/auth/login", json={"email": email, "password": password}, headers={"X-Forwarded-For": address})


def test_password_guessing_is_stopped_and_other_accounts_keep_working(client):
    for email in ("ana@example.com", "luis@example.com"):
        assert client.post("/api/auth/register", json={"adult": True, "email": email, "password": "correcta-1"}).status_code == 201
    # A made-up first address in the header does not reset the count
    codes = [_login(client, f"mala-{i}", address=f"10.0.0.{i}, 203.0.113.7").status_code for i in range(12)]
    assert codes == [401] * LoginThrottle.MAX_PER_ACCOUNT + [429] * 2
    blocked = _login(client, "correcta-1")
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in blocked.get_json()["error"]
    assert _login(client, "correcta-1", email="luis@example.com").status_code == 200


def test_a_good_login_clears_earlier_mistakes(client):
    client.post("/api/auth/register", json={"adult": True, "email": "ana@example.com", "password": "correcta-1"})
    for _ in range(3):
        for _ in range(LoginThrottle.MAX_PER_ACCOUNT - 1):
            assert _login(client, "mala").status_code == 401
        assert _login(client, "correcta-1").status_code == 200


def test_invite_codes_cannot_be_guessed_by_force(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_CODES", "seta-2027")
    client = create_app(account_path=tmp_path / "account.json").test_client()
    codes = [client.get(f"/api/auth/invite?code=x{i}").status_code for i in range(LoginThrottle.MAX_PER_ADDRESS + 1)]
    assert codes[0] == 200 and codes[-1] == 429
    assert client.get("/api/auth/invite").status_code == 200  # opening the page is never blocked


def test_the_window_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("boletus_madrid.auth.service.time.monotonic", lambda: now[0])
    throttle = LoginThrottle()
    for _ in range(LoginThrottle.MAX_PER_ACCOUNT):
        throttle.failed("ana@example.com", "a")
    assert throttle.retry_after("ANA@example.com ", "b") > 0
    now[0] += LoginThrottle.WINDOW_S + 1
    assert throttle.retry_after("ana@example.com", "b") == 0


def test_throttle_hard_caps_memory_under_active_spray(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("boletus_madrid.auth.service.time.monotonic", lambda: now[0])
    throttle = LoginThrottle()
    for i in range(LoginThrottle.MAX_ENTRIES + 500):
        throttle.failed(f"spray{i}@example.com", f"198.51.100.{i % 250}")
    assert len(throttle._failures) <= LoginThrottle.MAX_ENTRIES


def test_google_auth_invite_code_guessing_is_throttled(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_CODES", "seta-2027")
    client = create_app(
        account_path=tmp_path / "account.json",
        auth_store=AuthStore(db_path=tmp_path / "auth.db"),
    ).test_client()
    codes = [
        client.post(
            "/api/auth/google",
            json={"email": f"bot{i}@gmail.com", "invite_code": f"guess-{i}"},
            headers={"X-Forwarded-For": "203.0.113.99"},
        ).status_code
        for i in range(LoginThrottle.MAX_PER_ADDRESS + 2)
    ]
    assert codes[0] == 403 and codes[-1] == 429


def _google_client(tmp_path, monkeypatch, google_email):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_CODES", "seta-2027")
    monkeypatch.setattr(AuthStore, "_verify_google_id_token", staticmethod(lambda _t: (google_email, "sub-1", "Nombre")))
    auth = AuthStore(db_path=tmp_path / "auth.db")
    auth.register_email(email="ana@example.com", password="una-clave-larga", name="Ana")
    return create_app(account_path=tmp_path / "account.json", auth_store=auth).test_client()


def test_google_invitation_looks_at_the_verified_address(tmp_path, monkeypatch):
    client = _google_client(tmp_path, monkeypatch, "otra@gmail.com")

    def enter(**extra):
        return client.post("/api/auth/google", json={"adult": True, "id_token": "t", **extra})

    # Typing the address of somebody who already has an account no longer opens the door
    refused = enter(email="ana@example.com")
    assert refused.status_code == 403 and refused.get_json()["code"] == "INVITE_REQUIRED"
    assert enter(email="ana@example.com", invite_code="seta-2027").get_json()["user"]["email"] == "otra@gmail.com"
    assert enter().status_code == 200  # the account exists now: no code needed any more


def test_a_member_enters_with_google_without_a_code(tmp_path, monkeypatch):
    client = _google_client(tmp_path, monkeypatch, "ana@example.com")
    assert client.post("/api/auth/google", json={"id_token": "t"}).status_code == 200


def test_google_with_another_account_does_not_reset_the_password_limit(tmp_path, monkeypatch):
    client = _google_client(tmp_path, monkeypatch, "otra@gmail.com")

    def guess(i):
        return client.post("/api/auth/login", json={"email": "ana@example.com", "password": "mala"},
                           headers={"X-Forwarded-For": f"198.51.100.{i}"}).status_code

    assert [guess(i) for i in range(LoginThrottle.MAX_PER_ACCOUNT)] == [401] * LoginThrottle.MAX_PER_ACCOUNT
    entered = client.post("/api/auth/google", json={"id_token": "t", "email": "ana@example.com", "invite_code": "seta-2027", "adult": True},
                          headers={"X-Forwarded-For": "203.0.113.5"})
    assert entered.status_code == 200 and guess(99) == 429


def test_only_adults_open_an_account(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    client = create_app(account_path=tmp_path / "account.json", auth_store=AuthStore(db_path=tmp_path / "auth.db")).test_client()
    form = {"email": "ana@example.com", "password": "una-clave-larga", "name": "Ana"}
    for said in ({}, {"adult": False}, {"adult": "no"}, {"adult": 1}):  # only a clear yes counts
        refused = client.post("/api/auth/register", json={**form, **said})
        assert refused.status_code == 400 and refused.get_json()["code"] == "ADULT_REQUIRED" and "18 años" in refused.get_json()["error"]
    opened = client.post("/api/auth/register", json={**form, "adult": True})
    assert opened.status_code == 201
    assert client.post("/api/auth/login", json=form).status_code == 200  # asked once, not at every visit


def test_google_asks_only_when_it_opens_the_account(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    monkeypatch.setattr(AuthStore, "_verify_google_id_token", staticmethod(lambda _t: ("ana@gmail.com", "sub-1", "Ana")))
    client = create_app(account_path=tmp_path / "account.json", auth_store=AuthStore(db_path=tmp_path / "auth.db")).test_client()
    assert client.post("/api/auth/google", json={"id_token": "t"}).get_json()["code"] == "ADULT_REQUIRED"
    assert client.post("/api/auth/google", json={"id_token": "t", "adult": True}).status_code == 200
    assert client.post("/api/auth/google", json={"id_token": "t"}).status_code == 200


def test_the_day_it_was_said_is_kept(tmp_path):
    store = AccountStore(account_path=tmp_path / "account.json")
    store.confirm_adult()
    first = store._read_raw()["adult_confirmed_at"]
    store.confirm_adult()
    assert first and store._read_raw()["adult_confirmed_at"] == first


def test_the_google_button_stays_hidden_unless_a_test_server_says_so(tmp_path, monkeypatch):
    from boletus_madrid.config import PROJECT_ROOT

    page = (PROJECT_ROOT / "web" / "login.html").read_text(encoding="utf-8")
    assert 'id="openGoogleBtn" hidden>' in page and "info.google_dev_login === true" in page
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    monkeypatch.setenv("BOLETARIA_JWT_SECRET", "una-clave-propia")
    client = create_app(account_path=tmp_path / "account.json", auth_store=AuthStore(db_path=tmp_path / "auth.db")).test_client()
    assert client.get("/api/auth/invite").get_json()["google_dev_login"] is False
    assert client.post("/api/auth/google", json={"email": "ana@example.com", "adult": True}).status_code == 401


def _closed_beta(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "1")
    monkeypatch.setenv("BOLETARIA_INVITE_CODES", "seta-2027, otro-codigo\n")
    return create_app(account_path=tmp_path / "account.json", auth_store=AuthStore(db_path=tmp_path / "auth.db")).test_client()


def test_an_invitation_opens_the_sign_up_page_and_nothing_else(tmp_path, monkeypatch):
    client = _closed_beta(tmp_path, monkeypatch)
    page = client.get("/login?invite=Seta-2027")
    assert page.status_code == 200 and b"adultInput" in page.data and page.headers["Cache-Control"] == "no-store"
    assert client.get("/acceso?invite=otro-codigo").status_code == 200
    for closed in ("/login", "/login?invite=", "/studio?invite=seta-2027", "/?invite=seta-2027", "/finde?invite=seta-2027"):
        assert client.get(closed).status_code == 302, closed
    assert client.get("/api/zones?invite=seta-2027").status_code == 401
    form = {"email": "ana@example.com", "password": "una-clave-larga", "name": "Ana", "adult": True}
    assert client.post("/api/auth/register", json=form).status_code == 403
    assert client.post("/api/auth/register", json={**form, "invite_code": "seta-2027"}).status_code == 201
    assert client.get("/studio").status_code == 200  # already inside


def test_wrong_invitations_are_explained_and_limited(tmp_path, monkeypatch):
    client = _closed_beta(tmp_path, monkeypatch)
    for _ in range(LoginThrottle.MAX_PER_ADDRESS):
        assert client.get("/login?invite=inventado").headers["Location"].endswith("/cuenta?invitacion=no-valida")
    assert client.get("/login?invite=seta-2027").headers["Location"].endswith("/cuenta?invitacion=espera")


def test_without_codes_no_invitation_works(tmp_path, monkeypatch):
    client = _closed_beta(tmp_path, monkeypatch)
    monkeypatch.delenv("BOLETARIA_INVITE_CODES")
    assert client.get("/login?invite=seta-2027").status_code == 302

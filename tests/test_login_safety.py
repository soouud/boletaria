"""Session key in production and password guessing."""

import pytest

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
        assert client.post("/api/auth/register", json={"email": email, "password": "correcta-1"}).status_code == 201
    # A made-up first address in the header does not reset the count
    codes = [_login(client, f"mala-{i}", address=f"10.0.0.{i}, 203.0.113.7").status_code for i in range(12)]
    assert codes == [401] * LoginThrottle.MAX_PER_ACCOUNT + [429] * 2
    blocked = _login(client, "correcta-1")
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in blocked.get_json()["error"]
    assert _login(client, "correcta-1", email="luis@example.com").status_code == 200


def test_a_good_login_clears_earlier_mistakes(client):
    client.post("/api/auth/register", json={"email": "ana@example.com", "password": "correcta-1"})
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


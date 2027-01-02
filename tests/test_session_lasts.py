"""La sesión dura mientras se usa, y si caduca no se lleva por delante el permiso guardado en el teléfono."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import time

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.auth import AuthStore, issue_jwt
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.findings import FindingsStore

ROOT = Path(__file__).resolve().parents[1]
SECRET, DAY, HEADER = "una-clave-de-prueba-larga", 86400, "X-Boletaria-Token"


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


@pytest.fixture()
def phone(engine, tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_INVITE_ONLY", "0")
    monkeypatch.delenv("BOLETARIA_JWT_TTL_SECONDS", raising=False)
    auth = AuthStore(db_path=tmp_path / "auth.db", jwt_secret=SECRET)
    app = create_app(engine=engine, findings_store=FindingsStore(db_path=tmp_path / "f.db"),
                     account_store=AccountStore(account_path=tmp_path / "a.json"), auth_store=auth)
    client = app.test_client()
    made = client.post("/api/auth/register", json={"email": "ana@example.com", "password": "secreta1", "name": "Ana", "adult": True}).get_json()
    client.delete_cookie("boletaria_token")

    def ask(days_old: int = 0, logged_in_days_ago: int | None = None, path: str = "/api/account", left: int = 5):
        now = int(time.time())
        extra = {} if logged_in_days_ago is None else {"auth_time": now - logged_in_days_ago * DAY}
        token = issue_jwt({"sub": made["user_id"], "email": "ana@example.com", "iat": now - days_old * DAY, "exp": now + left * DAY, **extra}, secret=SECRET)
        r = client.get(path, headers={"Authorization": f"Bearer {token}"})
        client.delete_cookie("boletaria_token")
        return r
    ask.auth, ask.uid = auth, made["user_id"]
    return ask


def test_quien_usa_la_app_no_tiene_que_volver_a_entrar(phone):
    assert HEADER not in phone(days_old=0).headers
    r = phone(days_old=25)
    claims = phone.auth.verify_token(r.headers[HEADER])
    assert claims["user_id"] == phone.uid and claims["exp"] > time.time() + 29 * DAY
    assert abs(claims["auth_time"] - (time.time() - 25 * DAY)) < 60  # se acuerda de cuándo entró de verdad
    assert r.headers["Cache-Control"] == "no-store" and "boletaria_token=" in r.headers["Set-Cookie"]
    assert r.headers[HEADER] not in r.get_data(as_text=True)  # el cuerpo se guarda en el teléfono sin cifrar


def test_a_los_seis_meses_hay_que_entrar_otra_vez(phone):
    last = phone.auth.verify_token(phone(days_old=3, logged_in_days_ago=170).headers[HEADER])
    assert 9 * DAY < last["exp"] - time.time() <= 10 * DAY
    assert HEADER not in phone(days_old=3, logged_in_days_ago=180).headers


@pytest.mark.parametrize("gate", ["0", "1"])
def test_caducar_no_es_lo_mismo_que_borrar_la_cuenta(phone, monkeypatch, gate):
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", gate)
    r = phone(left=-1)
    assert (r.status_code, r.get_json()["code"]) == (401, "SESSION_EXPIRED")
    phone.auth.delete_user(phone.uid)
    r = phone()
    assert (r.status_code, r.get_json()["code"]) == (401, "ACCOUNT_GONE")


def _node(tmp_path, script: str) -> dict:
    (tmp_path / "run.mjs").write_text(script, encoding="utf-8")
    done = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    if done.returncode and "bad option" in done.stderr:
        pytest.skip("Node demasiado antiguo para leer TypeScript")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="sin Node")
def test_en_el_telefono_solo_se_borra_lo_suyo_al_salir_o_al_entrar_otra_persona(tmp_path):
    source = (ROOT / "mobile/src/api/client.ts").read_text(encoding="utf-8")
    start = source.index("const SERVER_URL_KEY")
    assert "import" not in re.sub(r"(?s)import .*?;\n", "", source[:start])
    (tmp_path / "client.ts").write_text(
        "const { AsyncStorage, SecureStore, forgetHolder, forgetPapers, NativeModules, getCachedOfflineForecast, getCachedOfflineImproving } = (globalThis as any).fake;\n"
        + source[start:], encoding="utf-8")
    out = _node(tmp_path, """
const disk = new Map(), safe = new Map(), mine = new Set();
globalThis.fake = { NativeModules: {}, forgetHolder: async () => { mine.delete("dni"); }, forgetPapers: async () => { mine.delete("pdf"); },
  AsyncStorage: { getItem: async (k) => disk.get(k) ?? null, setItem: async (k, v) => { disk.set(k, v); }, multiRemove: async (ks) => ks.forEach((k) => disk.delete(k)) },
  SecureStore: { getItemAsync: async (k) => safe.get(k) ?? null, setItemAsync: async (k, v) => { safe.set(k, v); }, deleteItemAsync: async (k) => { safe.delete(k); } } };
const c = await import("./client.ts"), CHAT = "boletaria_recolector_sessions_v1", out = {};
const enter = (email) => c.saveAuthSession({ email, name: "x", provider: "email", signedInAt: "", accessToken: "tok-" + email });
const fill = () => { mine.add("dni"); mine.add("pdf"); disk.set(CHAT, "hola"); };
const left = () => [...mine, ...(disk.has(CHAT) ? ["chat"] : [])].sort().join();
await enter("Ana@example.com"); fill();
await c.expireAuthSession(); out.expired = [left(), c.getAuthToken(), safe.size, await c.loadAuthSession()];
await enter("ana@example.com"); out.back = left();
await c.expireAuthSession(); await enter("luis@example.com"); out.other = left(); fill();
await c.clearAuthSession(); out.logout = [left(), safe.size, disk.size];
await enter("ana@example.com"); fill(); globalThis.fetch = async (_u, o) => new Response("{}", { headers: o.headers.Authorization === "Bearer tok-ana@example.com" ? { "X-Boletaria-Token": "nuevo" } : {} });
await new c.BoletariaApi("https://s").getAccount(); out.renewed = [c.getAuthToken(), [...safe.values()], [...disk.values()].join().includes("nuevo")];
await c.keepRenewedToken("tarde", "tok-ana@example.com"); out.late = c.getAuthToken();
console.log(JSON.stringify(out));
""")
    assert out["expired"] == ["chat,dni,pdf", None, 0, None] and out["back"] == "chat,dni,pdf"
    assert out["other"] == "" and out["logout"] == ["", 0, 0]
    assert out["renewed"] == ["nuevo", ["nuevo"], False] and out["late"] == "nuevo"


def test_sin_cobertura_no_se_inventa_una_cuenta_vacia():
    app = (ROOT / "mobile/App.tsx").read_text(encoding="utf-8")
    guard = app.index("if (!__DEV__) {")
    assert guard < app.index("Local preview without a server") < app.index('calibration_status: "Sin calibrar"')
    assert 'resetSessionToLogin(err.code === "ACCOUNT_GONE")' in app and "resetSessionToLogin(true)" not in app


@pytest.mark.skipif(shutil.which("node") is None, reason="sin Node")
def test_la_web_guarda_la_sesion_nueva_y_suelta_la_caducada(tmp_path):
    (tmp_path / "auth.js").write_text((ROOT / "web/header_auth.js").read_text(encoding="utf-8"), encoding="utf-8")
    out = _node(tmp_path, """
import fs from "node:fs"; import vm from "node:vm";
const store = new Map(), sent = []; let answer;
const window = { location: { origin: "https://b", pathname: "/" }, localStorage: { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: (k) => store.delete(k) },
  fetch: async (u, o) => { const a = new Headers(o?.headers).get("authorization"); sent.push(a); return answer(a); }, addEventListener() {}, dispatchEvent() {} };
const document = { readyState: "loading", addEventListener() {}, querySelectorAll: () => [], querySelector: () => null, getElementById: () => null };
vm.runInNewContext(fs.readFileSync("auth.js", "utf8"), { window, document, Headers, URL, Request, Response, console, setTimeout, CustomEvent: class {}, Event: class {}, Promise, Object, String });
const K = "boletaria_access_token", out = {}, go = async (tok, a, u = "https://b/api/summary", o) => { store.set(K, tok); sent.length = 0; answer = a; const r = await window.fetch(u, o); return [r.status, store.get(K) ?? null, sent.length]; };
const no = (code) => new Response(JSON.stringify({ error: "x", code }), { status: 401 });
out.renewed = await go("viejo", () => new Response("{}", { headers: { "X-Boletaria-Token": "nuevo" } }));
out.expired = await go("viejo", (a) => (a ? no("SESSION_EXPIRED") : new Response("{}")));
out.password = await go("bueno", () => no(undefined), "https://b/api/auth/login", { method: "POST" });
out.post = await go("viejo", () => no("SESSION_EXPIRED"), "https://b/api/findings", { method: "POST" });
console.log(JSON.stringify(out));
""")
    assert out["renewed"] == [200, "nuevo", 1]
    assert out["expired"] == [200, None, 2]  # el mapa no necesita cuenta: se pide otra vez sin ella
    assert out["password"] == [401, "bueno", 1]  # equivocarse de contraseña no cierra la sesión que ya había
    assert out["post"] == [401, None, 1]  # un envío no se repite solo

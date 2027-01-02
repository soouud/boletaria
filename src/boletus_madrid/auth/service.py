"""Pure-stdlib multi-user authentication, HS256 JWT, push tokens & calendar watches.

Zero mandatory third-party dependencies so the backend runs out-of-the-box in any
standard Python 3 virtual environment.
"""

from __future__ import annotations

import base64
from collections import OrderedDict
from datetime import date, datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import urllib.error
from urllib.parse import urlencode
import urllib.request

from ..config import DATA_DIR
from ..storage.supabase_data import StorageUnavailable, SupabaseRest, is_uuid

DEFAULT_DEV_JWT_SECRET = "boletaria-local-dev-jwt-secret-change-in-production"
DEFAULT_JWT_TTL_SECONDS = 30 * 24 * 3600  # 30 days
RENEW_AFTER_SECONDS = 24 * 3600  # a session in use gets a new token once a day...
MAX_SESSION_SECONDS = 180 * 24 * 3600  # ...until half a year after the password or Google login
PBKDF2_ITERATIONS = 120_000
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
DEFAULT_PRIVILEGED_EMAILS = "acorrochanon@gmail.com"


def _parse_email_allowlist(raw: str) -> Set[str]:
    return {item.strip().lower() for item in str(raw or "").split(",") if item.strip()}


def get_privileged_access(email: Optional[str]) -> Dict[str, bool]:
    """Return confidential section access flags for the given user email."""
    clean = str(email or "").strip().lower()
    if not clean:
        return {"can_view_investors": False, "can_view_technology": False}

    raw_priv = os.environ.get("BOLETARIA_PRIVILEGED_EMAILS")
    if raw_priv is None:
        raw_priv = DEFAULT_PRIVILEGED_EMAILS
    priv_emails = _parse_email_allowlist(raw_priv)
    investors_emails = priv_emails | _parse_email_allowlist(
        os.environ.get("BOLETARIA_INVESTORS_EMAILS", "")
    )
    tech_emails = priv_emails | _parse_email_allowlist(
        os.environ.get("BOLETARIA_TECH_EMAILS", "")
    )
    return {
        "can_view_investors": clean in investors_emails,
        "can_view_technology": clean in tech_emails,
    }


class AuthError(ValueError):
    """Base authentication / authorization error."""


class EmailAlreadyExistsError(AuthError):
    """Raised when registering an email that already exists."""


class InvalidCredentialsError(AuthError):
    """Raised on wrong email/password or invalid Google token."""


class InviteRequiredError(AuthError):
    """Raised when a new account would be opened by somebody nobody invited."""

    def __init__(self) -> None:
        super().__init__("El registro está disponible únicamente mediante invitación. "
                         "Si has recibido nuestro correo, accede desde tu enlace personal.")


class AdultRequiredError(AuthError):
    """Raised when a new account would be opened without saying that its owner is 18 or older."""

    def __init__(self) -> None:
        super().__init__("Para abrir una cuenta tienes que confirmar que has cumplido 18 años.")


class InvalidTokenError(AuthError):
    """Raised when a JWT is malformed, tampered, or expired."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def _normalize_email(email: Optional[str]) -> str:
    clean = str(email or "").strip().lower()
    if not clean or "@" not in clean or "." not in clean.split("@", 1)[-1]:
        raise AuthError("Introduce un correo electrónico válido.")
    local, domain = clean.split("@", 1)
    if not local or not domain or domain.startswith(".") or domain.endswith("."):
        raise AuthError("Introduce un correo electrónico válido.")
    return clean


def _infer_name_from_email(email: str) -> str:
    local = email.split("@", 1)[0].strip()
    parts = [p for p in local.replace(".", " ").replace("_", " ").replace("-", " ").split() if p]
    if not parts:
        return "Explorador"
    return " ".join(p.capitalize() for p in parts[:3])


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Hash a password using salted PBKDF2-HMAC-SHA256."""
    if not isinstance(password, str) or len(password) < 6:
        raise AuthError("La contraseña debe tener al menos 6 caracteres.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64url_encode(salt)}${_b64url_encode(dk)}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a PBKDF2-HMAC-SHA256 hash."""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_s, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(dk_b64)
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def _get_primary_jwt_secret(explicit_secret: Optional[str] = None) -> str:
    if explicit_secret:
        return explicit_secret
    env_secret = os.environ.get("BOLETARIA_JWT_SECRET", "").strip()
    if env_secret and env_secret != DEFAULT_DEV_JWT_SECRET:
        return env_secret
    if runs_in_production():
        raise RuntimeError(
            "Falta BOLETARIA_JWT_SECRET. La clave de pruebas está en el código: con ella cualquiera entraría como otro usuario."
        )
    return DEFAULT_DEV_JWT_SECRET


def runs_in_production() -> bool:
    """Cloud Run always sets K_SERVICE, even if someone forgets BOLETARIA_ENV."""
    return os.environ.get("BOLETARIA_ENV", "").strip().lower() == "production" or bool(os.environ.get("K_SERVICE"))


def require_production_secret() -> None:
    """Stop at start-up, not at the first login, when the session key is missing."""
    if runs_in_production():
        _get_primary_jwt_secret()


class LoginThrottle:
    """Slows down password guessing: counts failed attempts per account and per address in a sliding window.

    It lives in memory, so each server instance counts on its own.
    """

    WINDOW_S = 900.0
    MAX_PER_ACCOUNT = 10
    MAX_PER_ADDRESS = 40
    MAX_ENTRIES = 4096

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures: OrderedDict[str, List[float]] = OrderedDict()

    def _limits(self, email: Any, address: str) -> List[Tuple[str, int]]:
        account = str(email or "").strip().lower()
        out = [(f"ip:{address}", self.MAX_PER_ADDRESS)]
        return out + [(f"mail:{account}", self.MAX_PER_ACCOUNT)] if account else out

    def retry_after(self, email: Any, address: str) -> int:
        """Seconds to wait before another attempt; 0 when it may go ahead."""
        now = time.monotonic()
        wait = 0.0
        with self._lock:
            for key, limit in self._limits(email, address):
                recent = [t for t in self._failures.get(key, []) if now - t < self.WINDOW_S]
                if recent:
                    self._failures[key] = recent
                    self._failures.move_to_end(key)
                else:
                    self._failures.pop(key, None)
                if len(recent) >= limit:
                    wait = max(wait, recent[-limit] + self.WINDOW_S - now)
        return int(wait) + 1 if wait > 0 else 0

    def failed(self, email: Any, address: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._failures) >= self.MAX_ENTRIES:
                expired = [k for k, v in self._failures.items() if not v or now - v[-1] >= self.WINDOW_S]
                for k in expired:
                    self._failures.pop(k, None)
            for key, _ in self._limits(email, address):
                existing = self._failures.get(key)
                if existing is not None:
                    recent = [t for t in existing if now - t < self.WINDOW_S]
                    recent.append(now)
                    self._failures[key] = recent
                    self._failures.move_to_end(key)
                else:
                    while len(self._failures) >= self.MAX_ENTRIES:
                        self._failures.popitem(last=False)
                    self._failures[key] = [now]

    def succeeded(self, email: Any) -> None:
        with self._lock:
            self._failures.pop(f"mail:{str(email or '').strip().lower()}", None)


def _default_ttl_seconds() -> int:
    try:
        return int(os.environ.get("BOLETARIA_JWT_TTL_SECONDS", "").strip() or DEFAULT_JWT_TTL_SECONDS)
    except ValueError:
        return DEFAULT_JWT_TTL_SECONDS


def issue_jwt(
    payload: Dict[str, Any],
    *,
    secret: Optional[str] = None,
    ttl_seconds: Optional[int] = None,
) -> str:
    """Create a compact HS256 JWT."""
    now = int(time.time())
    ttl = _default_ttl_seconds() if ttl_seconds is None else int(ttl_seconds)

    claims = dict(payload)
    claims.setdefault("iat", now)
    claims.setdefault("exp", now + max(1, ttl))
    claims.setdefault("iss", "boletaria")

    header_b64 = _b64url_encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    key = _get_primary_jwt_secret(secret).encode("utf-8")
    sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def _verify_hs256_signature(signing_input: bytes, signature: bytes, secret: str) -> bool:
    expected = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return hmac.compare_digest(signature, expected)


def verify_jwt(
    token: str,
    *,
    secret: Optional[str] = None,
    supabase_secret: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify an HS256 JWT using BOLETARIA_JWT_SECRET or optional SUPABASE_JWT_SECRET."""
    raw = str(token or "").strip()
    parts = raw.split(".")
    if len(parts) != 3:
        raise InvalidTokenError("Token JWT con formato inválido.")

    header_b64, payload_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        signature = _b64url_decode(sig_b64)
    except Exception as exc:
        raise InvalidTokenError("No se pudo decodificar el token JWT.") from exc

    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise InvalidTokenError("Estructura de token JWT inválida.")
    if header.get("alg") != "HS256":
        raise InvalidTokenError("Algoritmo JWT no soportado (se requiere HS256).")

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    primary = _get_primary_jwt_secret(secret)
    supa = supabase_secret if supabase_secret is not None else os.environ.get("SUPABASE_JWT_SECRET", "").strip()

    matched_source: Optional[str] = None
    if _verify_hs256_signature(signing_input, signature, primary):
        matched_source = "boletaria"
    elif supa and _verify_hs256_signature(signing_input, signature, supa):
        matched_source = "supabase"

    if matched_source is None:
        raise InvalidTokenError("Firma del token JWT inválida.")

    now = int(time.time())
    exp = payload.get("exp")
    if exp is not None:
        try:
            if now >= int(exp):
                raise InvalidTokenError("El token de sesión ha expirado.")
        except (TypeError, ValueError) as exc:
            raise InvalidTokenError("Campo 'exp' del token inválido.") from exc

    nbf = payload.get("nbf")
    if nbf is not None:
        try:
            if now < int(nbf):
                raise InvalidTokenError("El token todavía no es válido.")
        except (TypeError, ValueError) as exc:
            raise InvalidTokenError("Campo 'nbf' del token inválido.") from exc

    sub = str(payload.get("sub") or payload.get("user_id") or "").strip()
    if not sub:
        raise InvalidTokenError("El token JWT no contiene identificador de usuario.")

    out = dict(payload)
    out["sub"] = sub
    out["user_id"] = sub
    out["_verified_by"] = matched_source
    return out


class AuthStore:
    """Multi-user auth store backed by Supabase Auth (cloud) or SQLite (local/dev)."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        jwt_secret: Optional[str] = None,
        supabase_jwt_secret: Optional[str] = None,
        supabase_url: Optional[str] = None,
        supabase_service_key: Optional[str] = None,
        auth_backend: Optional[str] = None,
        data_rest: Optional[SupabaseRest] = None,
    ):
        self._data_rest = data_rest  # when set, phones and watched days of real users live in Supabase
        self.db_path = Path(db_path) if db_path is not None else (DATA_DIR / "auth.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._jwt_secret = jwt_secret
        self._supabase_jwt_secret = supabase_jwt_secret
        self._supabase_url = (
            supabase_url if supabase_url is not None else os.environ.get("SUPABASE_URL", "")
        ).strip().rstrip("/")
        self._supabase_service_key = (
            supabase_service_key
            if supabase_service_key is not None
            else os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        ).strip()

        raw_backend = (
            auth_backend
            if auth_backend is not None
            else os.environ.get("BOLETARIA_AUTH_BACKEND", "")
        ).strip().lower()
        if raw_backend == "supabase":
            self._use_supabase_auth = bool(self._supabase_url and self._supabase_service_key)
        elif raw_backend in {"local", "sqlite"}:
            self._use_supabase_auth = False
        else:
            storage_backend = os.environ.get("BOLETARIA_STORAGE_BACKEND", "").strip().lower()
            self._use_supabase_auth = (
                storage_backend == "supabase"
                and bool(self._supabase_url and self._supabase_service_key)
            )
        self._init_db()

    @property
    def backend_name(self) -> str:
        return "supabase" if self._use_supabase_auth else "sqlite"

    def _supabase_headers(self) -> Dict[str, str]:
        headers = {
            "apikey": self._supabase_service_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        # New opaque sb_secret_ / sb_publishable_ keys must only be sent in `apikey`
        # (Supabase gateway rejects them in Authorization: Bearer). Legacy JWT keys use both.
        if self._supabase_service_key and not self._supabase_service_key.startswith(("sb_secret_", "sb_publishable_")):
            headers["Authorization"] = f"Bearer {self._supabase_service_key}"
        return headers

    def _supabase_request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Any]:
        url = f"{self._supabase_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            headers=self._supabase_headers(),
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw) if raw.strip() else {}
                return int(resp.status), parsed
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            try:
                parsed = json.loads(raw) if raw.strip() else {}
            except ValueError:
                parsed = {"message": raw}
            return int(exc.code), parsed
        except Exception as exc:
            raise StorageUnavailable(f"Error de conexión con Supabase Auth: {exc}") from exc

    def _cache_user_locally(self, user: Dict[str, Any]) -> None:
        uid = str(user.get("user_id") or "").strip()
        email = str(user.get("email") or "").strip().lower()
        if not uid or not email:
            return
        now = _utc_now_iso()
        with self._connect() as conn:
            # Clear any stale local row for the same email with a different user_id
            # (e.g. local SQLite -> Supabase UUID migration or re-created Auth account)
            conn.execute(
                "DELETE FROM auth_users WHERE email = ? AND user_id != ?",
                (email, uid),
            )
            conn.execute(
                """
                INSERT INTO auth_users (user_id, email, name, password_hash, provider, google_sub, created_at, updated_at)
                VALUES (?, ?, ?, '', ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    email = excluded.email,
                    name = excluded.name,
                    provider = excluded.provider,
                    google_sub = excluded.google_sub,
                    updated_at = excluded.updated_at
                """,
                (
                    uid,
                    email,
                    str(user.get("name") or ""),
                    str(user.get("provider") or "email"),
                    str(user.get("google_sub") or ""),
                    str(user.get("created_at") or now),
                    str(user.get("updated_at") or now),
                ),
            )
            conn.commit()

    def _supabase_user_to_dict(
        self,
        raw: Dict[str, Any],
        default_provider: str = "email",
    ) -> Dict[str, Any]:
        uid = str(raw.get("id") or "").strip()
        email = str(raw.get("email") or "").strip().lower()
        user_meta = raw.get("user_metadata") if isinstance(raw.get("user_metadata"), dict) else {}
        app_meta = raw.get("app_metadata") if isinstance(raw.get("app_metadata"), dict) else {}
        name = (
            str(user_meta.get("name") or user_meta.get("full_name") or "").strip()
            or (_infer_name_from_email(email) if email else "")
        )
        provider = str(app_meta.get("provider") or default_provider or "email")
        google_sub = str(user_meta.get("google_sub") or "")
        now = _utc_now_iso()
        user = {
            "user_id": uid,
            "email": email,
            "name": name,
            "provider": provider,
            "google_sub": google_sub,
            "created_at": str(raw.get("created_at") or now),
            "updated_at": str(raw.get("updated_at") or now),
        }
        self._cache_user_locally(user)
        return user

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT UNIQUE,
                    name TEXT,
                    password_hash TEXT,
                    provider TEXT,
                    google_sub TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS push_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    token TEXT NOT NULL,
                    platform TEXT DEFAULT '',
                    prefs_json TEXT DEFAULT '{}',
                    updated_at TEXT NOT NULL,
                    UNIQUE(user_id, token)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS calendar_watches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    watch_date TEXT NOT NULL,
                    zone_id TEXT NOT NULL,
                    species TEXT NOT NULL,
                    label TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(user_id, watch_date, zone_id, species)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_push_tokens_user ON push_tokens(user_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_calendar_watches_user ON calendar_watches(user_id, watch_date)"
            )
            conn.commit()

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "user_id": str(row["user_id"]),
            "email": str(row["email"] or ""),
            "name": str(row["name"] or ""),
            "provider": str(row["provider"] or "email"),
            "google_sub": str(row["google_sub"] or ""),
            "created_at": str(row["created_at"] or ""),
            "updated_at": str(row["updated_at"] or ""),
        }

    def issue_token(self, user: Dict[str, Any], ttl_seconds: Optional[int] = None) -> str:
        payload = {
            "sub": str(user["user_id"]),
            "email": str(user.get("email") or ""),
            "name": str(user.get("name") or ""),
            "provider": str(user.get("provider") or "email"),
        }
        return issue_jwt(payload, secret=self._jwt_secret, ttl_seconds=ttl_seconds)

    def renewed_token(self, claims: Dict[str, Any]) -> Optional[str]:
        """A fresh token for a session that is being used, or None if it is not time yet or it has lasted long enough.

        Without this everybody is thrown out 30 days after the login, in mid-season, even using the app every day."""
        if claims.get("_verified_by") != "boletaria":
            return None
        try:
            issued = int(claims["iat"])
            logged_in = int(claims.get("auth_time") or issued)
        except (KeyError, TypeError, ValueError):
            return None
        now = int(time.time())
        left = logged_in + MAX_SESSION_SECONDS - now
        if now - issued < RENEW_AFTER_SECONDS or left <= 0:
            return None
        keep = {k: claims[k] for k in ("sub", "email", "name", "provider") if k in claims}
        return issue_jwt({**keep, "auth_time": logged_in}, secret=self._jwt_secret, ttl_seconds=min(_default_ttl_seconds(), left))

    def verify_token(self, token: str) -> Dict[str, Any]:
        return verify_jwt(
            token,
            secret=self._jwt_secret,
            supabase_secret=self._supabase_jwt_secret,
        )

    # ------------------------------------------------------------------ users
    def register_email(
        self,
        email: str,
        password: str,
        name: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_email = _normalize_email(email)
        clean_name = str(name or "").strip()[:120] or _infer_name_from_email(clean_email)

        if self._use_supabase_auth:
            if not isinstance(password, str) or len(password) < 6:
                raise AuthError("La contraseña debe tener al menos 6 caracteres.")
            status, data = self._supabase_request(
                "POST",
                "/auth/v1/admin/users",
                {
                    "email": clean_email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"name": clean_name},
                },
            )
            if status in (200, 201) and isinstance(data, dict) and data.get("id"):
                return self._supabase_user_to_dict(data, default_provider="email")
            err_msg = str(
                (data.get("msg") or data.get("message") or data.get("error_description") or "")
                if isinstance(data, dict)
                else ""
            ).lower()
            err_code = str(data.get("error_code") or "" if isinstance(data, dict) else "").lower()
            if status == 422 or "already" in err_msg or "exists" in err_code or "email_exists" in err_code:
                raise EmailAlreadyExistsError("Ya existe una cuenta registrada con ese correo electrónico.")
            if status >= 500:
                raise StorageUnavailable(f"Supabase Auth no disponible al registrar ({status}).")
            raise AuthError(f"No se pudo registrar la cuenta ({status}).")

        pw_hash = hash_password(password)
        now = _utc_now_iso()
        user_id = f"usr_{secrets.token_hex(12)}"

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT user_id FROM auth_users WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if existing is not None:
                raise EmailAlreadyExistsError("Ya existe una cuenta registrada con ese correo electrónico.")
            conn.execute(
                """
                INSERT INTO auth_users (user_id, email, name, password_hash, provider, google_sub, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, clean_email, clean_name, pw_hash, "email", "", now, now),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM auth_users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return self._row_to_user(row)

    def login_email(self, email: str, password: str) -> Dict[str, Any]:
        clean_email = _normalize_email(email)
        if not isinstance(password, str) or not password:
            raise InvalidCredentialsError("Introduce tu contraseña.")

        if self._use_supabase_auth:
            status, data = self._supabase_request(
                "POST",
                "/auth/v1/token?grant_type=password",
                {
                    "email": clean_email,
                    "password": password,
                },
            )
            if status == 200 and isinstance(data, dict) and isinstance(data.get("user"), dict):
                return self._supabase_user_to_dict(data["user"], default_provider="email")
            if status in (400, 401):
                raise InvalidCredentialsError("Correo o contraseña incorrectos.")
            if status >= 500:
                raise StorageUnavailable(f"Supabase Auth no disponible al iniciar sesión ({status}).")
            raise AuthError(f"No se pudo iniciar sesión ({status}).")

        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM auth_users WHERE email = ?",
                (clean_email,),
            ).fetchone()

        if row is None:
            raise InvalidCredentialsError("Correo o contraseña incorrectos.")

        stored_hash = str(row["password_hash"] or "")
        if not stored_hash or not verify_password(password, stored_hash):
            raise InvalidCredentialsError("Correo o contraseña incorrectos.")

        return self._row_to_user(row)

    @staticmethod
    def _verify_google_id_token(id_token: str) -> Tuple[str, str, str]:
        """Verify a Google ID token via Google's tokeninfo endpoint."""
        url = f"{GOOGLE_TOKENINFO_URL}?{urlencode({'id_token': id_token})}"
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8")
                info = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raise InvalidCredentialsError("Token de Google inválido o expirado.") from exc
        except Exception as exc:
            raise InvalidCredentialsError("No se pudo verificar el token de Google.") from exc

        if not isinstance(info, dict):
            raise InvalidCredentialsError("Respuesta inválida al verificar Google.")

        google_sub = str(info.get("sub") or "").strip()
        email = str(info.get("email") or "").strip().lower()
        email_verified = info.get("email_verified")
        if email_verified in (False, "false", "False", 0, "0"):
            raise InvalidCredentialsError("La cuenta de Google no tiene el correo verificado.")
        if not google_sub or not email:
            raise InvalidCredentialsError("Token de Google incompleto (falta sub o email).")

        allowed_aud_raw = (
            os.environ.get("BOLETARIA_GOOGLE_CLIENT_ID")
            or os.environ.get("GOOGLE_CLIENT_ID")
            or ""
        ).strip()
        if allowed_aud_raw:
            allowed_auds = {a.strip() for a in allowed_aud_raw.split(",") if a.strip()}
            token_aud = str(info.get("aud") or "").strip()
            if token_aud not in allowed_auds:
                raise InvalidCredentialsError("Audiencia (aud) del token de Google no autorizada.")

        exp = info.get("exp")
        if exp is not None:
            try:
                if int(time.time()) >= int(exp):
                    raise InvalidCredentialsError("El token de Google ha expirado.")
            except (TypeError, ValueError):
                pass

        verified_name = str(info.get("name") or "").strip()
        return _normalize_email(email), google_sub, verified_name

    def login_google(
        self,
        id_token: Optional[str] = None,
        email: Optional[str] = None,
        name: Optional[str] = None,
        before_opening: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """`before_opening` may refuse a new account. It gets the address Google vouches for, not the one typed in the request."""
        google_sub = ""
        resolved_email = ""
        resolved_name = str(name or "").strip()[:120]

        clean_token = str(id_token or "").strip()
        if clean_token:
            v_email, v_sub, v_name = self._verify_google_id_token(clean_token)
            resolved_email = v_email
            google_sub = v_sub
            if v_name and not resolved_name:
                resolved_name = v_name[:120]
        else:
            if runs_in_production():
                raise InvalidCredentialsError(
                    "Se requiere un id_token verificado de Google en producción."
                )
            resolved_email = _normalize_email(email)

        if not resolved_name:
            resolved_name = _infer_name_from_email(resolved_email)

        if self._use_supabase_auth:
            existing = self.get_user_by_email(resolved_email)
            if existing is not None:
                if google_sub and existing.get("google_sub") != google_sub:
                    self._supabase_request(
                        "PUT",
                        f"/auth/v1/admin/users/{existing['user_id']}",
                        {"user_metadata": {"name": existing.get("name") or resolved_name, "google_sub": google_sub}},
                    )
                    existing["google_sub"] = google_sub
                    self._cache_user_locally(existing)
                return existing

            if before_opening is not None:
                before_opening(resolved_email)
            status, data = self._supabase_request(
                "POST",
                "/auth/v1/admin/users",
                {
                    "email": resolved_email,
                    "password": secrets.token_urlsafe(32),
                    "email_confirm": True,
                    "user_metadata": {"name": resolved_name, "google_sub": google_sub},
                    "app_metadata": {"provider": "google"},
                },
            )
            if status in (200, 201) and isinstance(data, dict) and data.get("id"):
                return self._supabase_user_to_dict(data, default_provider="google")
            if status >= 500:
                raise StorageUnavailable(f"Supabase Auth no disponible con Google ({status}).")
            raise AuthError(f"No se pudo completar el acceso con Google ({status}).")

        now = _utc_now_iso()
        with self._connect() as conn:
            row = None
            if google_sub:
                row = conn.execute(
                    "SELECT * FROM auth_users WHERE google_sub = ?",
                    (google_sub,),
                ).fetchone()
            if row is None:
                row = conn.execute(
                    "SELECT * FROM auth_users WHERE email = ?",
                    (resolved_email,),
                ).fetchone()

            if row is not None:
                uid = str(row["user_id"])
                new_sub = google_sub or str(row["google_sub"] or "")
                new_name = str(row["name"] or "").strip() or resolved_name
                conn.execute(
                    """
                    UPDATE auth_users
                    SET google_sub = ?, name = ?, updated_at = ?
                    WHERE user_id = ?
                    """,
                    (new_sub, new_name, now, uid),
                )
                conn.commit()
                updated = conn.execute(
                    "SELECT * FROM auth_users WHERE user_id = ?",
                    (uid,),
                ).fetchone()
                return self._row_to_user(updated)

            if before_opening is not None:
                before_opening(resolved_email)
            uid = f"usr_{secrets.token_hex(12)}"
            conn.execute(
                """
                INSERT INTO auth_users (user_id, email, name, password_hash, provider, google_sub, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, resolved_email, resolved_name, "", "google", google_sub, now, now),
            )
            conn.commit()
            created = conn.execute(
                "SELECT * FROM auth_users WHERE user_id = ?",
                (uid,),
            ).fetchone()
            return self._row_to_user(created)

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        uid = str(user_id or "").strip()
        if not uid:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM auth_users WHERE user_id = ?",
                (uid,),
            ).fetchone()
        if row is not None:
            return self._row_to_user(row)
        if self._use_supabase_auth:
            status, data = self._supabase_request("GET", f"/auth/v1/admin/users/{uid}")
            if status == 200 and isinstance(data, dict) and data.get("id"):
                return self._supabase_user_to_dict(data)
            if status == 429 or status >= 500:  # not knowing is not the same as "this account was deleted"
                raise StorageUnavailable("Supabase no ha podido confirmar la cuenta.")
        return None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        try:
            clean_email = _normalize_email(email)
        except AuthError:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM auth_users WHERE email = ?",
                (clean_email,),
            ).fetchone()
        if row is not None:
            return self._row_to_user(row)
        if self._use_supabase_auth:
            for page in range(1, 11):
                status, data = self._supabase_request(
                    "GET",
                    f"/auth/v1/admin/users?page={page}&per_page=100",
                )
                if status != 200:
                    break
                users = data.get("users") if isinstance(data, dict) else (data if isinstance(data, list) else [])
                if not isinstance(users, list) or not users:
                    break
                for item in users:
                    if isinstance(item, dict) and str(item.get("email") or "").strip().lower() == clean_email:
                        return self._supabase_user_to_dict(item)
                if len(users) < 100:
                    break
        return None

    def delete_user(self, user_id: str) -> bool:
        uid = str(user_id or "").strip()
        if not uid:
            return False
        deleted_remote = False
        if self._use_supabase_auth:
            status, _ = self._supabase_request("DELETE", f"/auth/v1/admin/users/{uid}")
            deleted_remote = status in (200, 204)
            if not deleted_remote and status != 404:
                raise StorageUnavailable("Supabase no ha podido borrar la cuenta.")
        rest = self._remote(uid)
        if rest is not None:
            for table in ("push_tokens", "calendar_watches"):
                rest.request("DELETE", table, {"user_id": f"eq.{uid}"}, prefer="return=minimal")
        with self._connect() as conn:
            conn.execute("DELETE FROM push_tokens WHERE user_id = ?", (uid,))
            conn.execute("DELETE FROM calendar_watches WHERE user_id = ?", (uid,))
            cur = conn.execute("DELETE FROM auth_users WHERE user_id = ?", (uid,))
            conn.commit()
            return deleted_remote or (cur.rowcount > 0)

    # ------------------------------------------------------------------ push tokens
    def _remote(self, uid: str) -> Optional[SupabaseRest]:
        return self._data_rest if self._data_rest is not None and is_uuid(uid) else None

    @staticmethod
    def _remote_push_token(r: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": int(r["num_id"]),
            "user_id": str(r["user_id"]),
            "token": str(r["token"]),
            "platform": str(r.get("platform") or ""),
            "prefs": r["prefs_json"] if isinstance(r.get("prefs_json"), dict) else {},
            "updated_at": str(r["updated_at"]),
        }

    @staticmethod
    def _remote_watch(r: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": int(r["num_id"]),
            "user_id": str(r["user_id"]),
            "date": str(r["watch_date"]),
            "watch_date": str(r["watch_date"]),
            "zone_id": str(r["zone_id"]),
            "species": str(r["species"]),
            "label": str(r.get("label") or ""),
            "created_at": str(r["created_at"]),
        }

    def list_alert_targets(self, min_date: str, max_date: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Watched days in the range and every registered phone, for the daily alerts job."""
        if self._data_rest is None:
            raise AuthError("Los avisos solo se leen de Supabase cuando está configurado.")
        watches = self._data_rest.select_all("calendar_watches", {
            "select": "*", "order": "watch_date.asc,num_id.asc",
            "and": f"(watch_date.gte.{min_date},watch_date.lte.{max_date})",
        })
        tokens = self._data_rest.select_all("push_tokens", {"select": "*", "order": "updated_at.desc,num_id.desc"})
        return [self._remote_watch(r) for r in watches], [self._remote_push_token(r) for r in tokens]

    def register_push_token(
        self,
        user_id: str,
        token: str,
        platform: str = "",
        prefs: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        uid = str(user_id or "default").strip() or "default"
        clean_token = str(token or "").strip()
        if not clean_token:
            raise AuthError("El campo 'token' de notificación es obligatorio.")
        clean_platform = str(platform or "").strip().lower()[:32]
        clean_prefs = dict(prefs) if isinstance(prefs, dict) else {}
        prefs_json = json.dumps(clean_prefs, ensure_ascii=False)
        now = _utc_now_iso()
        rest = self._remote(uid)
        if rest is not None:
            rows = rest.request(
                "POST", "push_tokens", {"on_conflict": "user_id,token"},
                body={"user_id": uid, "token": clean_token, "platform": clean_platform, "prefs_json": clean_prefs,
                      "updated_at": now},
                prefer="resolution=merge-duplicates,return=representation",
            )
            return self._remote_push_token(rows[0])

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO push_tokens (user_id, token, platform, prefs_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, token) DO UPDATE SET
                    platform = excluded.platform,
                    prefs_json = excluded.prefs_json,
                    updated_at = excluded.updated_at
                """,
                (uid, clean_token, clean_platform, prefs_json, now),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM push_tokens WHERE user_id = ? AND token = ?",
                (uid, clean_token),
            ).fetchone()
        return self._row_to_push_token(row)

    @staticmethod
    def _row_to_push_token(row: sqlite3.Row) -> Dict[str, Any]:
        try:
            prefs = json.loads(row["prefs_json"] or "{}")
            if not isinstance(prefs, dict):
                prefs = {}
        except ValueError:
            prefs = {}
        return {
            "id": int(row["id"]),
            "user_id": str(row["user_id"]),
            "token": str(row["token"]),
            "platform": str(row["platform"] or ""),
            "prefs": prefs,
            "updated_at": str(row["updated_at"]),
        }

    def list_push_tokens(self, user_id: str) -> List[Dict[str, Any]]:
        uid = str(user_id or "default").strip() or "default"
        rest = self._remote(uid)
        if rest is not None:
            return [self._remote_push_token(r) for r in rest.select_all(
                "push_tokens", {"user_id": f"eq.{uid}", "select": "*", "order": "updated_at.desc,num_id.desc"})]
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM push_tokens WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
                (uid,),
            ).fetchall()
        return [self._row_to_push_token(r) for r in rows]

    # ------------------------------------------------------------------ calendar watches
    @staticmethod
    def _row_to_watch(row: sqlite3.Row) -> Dict[str, Any]:
        wdate = str(row["watch_date"])
        return {
            "id": int(row["id"]),
            "user_id": str(row["user_id"]),
            "date": wdate,
            "watch_date": wdate,
            "zone_id": str(row["zone_id"]),
            "species": str(row["species"]),
            "label": str(row["label"] or ""),
            "created_at": str(row["created_at"]),
        }

    def list_watches(self, user_id: str) -> List[Dict[str, Any]]:
        uid = str(user_id or "default").strip() or "default"
        rest = self._remote(uid)
        if rest is not None:
            return [self._remote_watch(r) for r in rest.select_all(
                "calendar_watches", {"user_id": f"eq.{uid}", "select": "*", "order": "watch_date.asc,num_id.asc"})]
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM calendar_watches WHERE user_id = ? ORDER BY watch_date ASC, id ASC",
                (uid,),
            ).fetchall()
        return [self._row_to_watch(r) for r in rows]

    def add_watch(
        self,
        user_id: str,
        watch_date: str,
        zone_id: str,
        species: str,
        label: str = "",
    ) -> Dict[str, Any]:
        uid = str(user_id or "default").strip() or "default"
        clean_date = str(watch_date or "").strip()[:10]
        try:
            date.fromisoformat(clean_date)
        except ValueError as exc:
            raise AuthError("Introduce una fecha válida (YYYY-MM-DD).") from exc

        clean_zone = str(zone_id or "").strip()[:80]
        clean_species = str(species or "").strip()[:40]
        if not clean_zone:
            raise AuthError("El campo 'zone_id' es obligatorio.")
        if not clean_species:
            raise AuthError("El campo 'species' es obligatorio.")
        from ..account.store import VALID_SPECIES, VALID_ZONES
        if clean_zone not in VALID_ZONES and not clean_zone.startswith(("cz-", "custom_")):
            raise ValueError(f"Comarca no válida: '{clean_zone}'.")
        if clean_species not in VALID_SPECIES:
            raise ValueError(f"Especie no válida: '{clean_species}'.")
        clean_label = str(label or "").strip()[:140]
        now = _utc_now_iso()
        rest = self._remote(uid)
        if rest is not None:
            rows = rest.request(
                "POST", "calendar_watches", {"on_conflict": "user_id,watch_date,zone_id,species"},
                body={"user_id": uid, "watch_date": clean_date, "zone_id": clean_zone, "species": clean_species,
                      "label": clean_label},
                prefer="resolution=merge-duplicates,return=representation",
            )
            return self._remote_watch(rows[0])

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO calendar_watches (user_id, watch_date, zone_id, species, label, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, watch_date, zone_id, species) DO UPDATE SET
                    label = excluded.label
                """,
                (uid, clean_date, clean_zone, clean_species, clean_label, now),
            )
            conn.commit()
            row = conn.execute(
                """
                SELECT * FROM calendar_watches
                WHERE user_id = ? AND watch_date = ? AND zone_id = ? AND species = ?
                """,
                (uid, clean_date, clean_zone, clean_species),
            ).fetchone()
        return self._row_to_watch(row)

    def remove_watch(
        self,
        user_id: str,
        watch_date: str,
        zone_id: Optional[str] = None,
        species: Optional[str] = None,
    ) -> bool:
        uid = str(user_id or "default").strip() or "default"
        clean_date = str(watch_date or "").strip()[:10]
        if not clean_date:
            return False
        rest = self._remote(uid)
        if rest is not None:
            filters = {"user_id": f"eq.{uid}", "watch_date": f"eq.{clean_date}", "select": "num_id"}
            if zone_id:
                filters["zone_id"] = f"eq.{str(zone_id).strip()}"
            if species:
                filters["species"] = f"eq.{str(species).strip()}"
            return bool(rest.request("DELETE", "calendar_watches", filters, prefer="return=representation"))

        clauses = ["user_id = ?", "watch_date = ?"]
        params: List[Any] = [uid, clean_date]
        if zone_id:
            clauses.append("zone_id = ?")
            params.append(str(zone_id).strip())
        if species:
            clauses.append("species = ?")
            params.append(str(species).strip())

        sql = f"DELETE FROM calendar_watches WHERE {' AND '.join(clauses)}"
        with self._connect() as conn:
            cur = conn.execute(sql, tuple(params))
            conn.commit()
            return cur.rowcount > 0

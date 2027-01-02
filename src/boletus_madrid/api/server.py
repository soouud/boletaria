"""Flask REST & WebMercator 3D Terrain-RGB / Layer Tile Server."""

import base64
import calendar as _calendar
from collections import OrderedDict, deque
import hmac
from html import escape as _html_escape
import json
import logging
import math
import os
from datetime import date, timedelta
from pathlib import Path
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote as _url_quote
import numpy as np
from flask import Flask, Response, jsonify, make_response, redirect, request, send_from_directory

from . import legal_pages
from ..account import AccountStore
from ..account.store import MultiUserAccountManager, VALID_SPECIES, VALID_ZONES
from ..auth import (
    AdultRequiredError,
    AuthError,
    AuthStore,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    InvalidTokenError,
    InviteRequiredError,
)
from ..auth.service import LoginThrottle, get_privileged_access, require_production_secret, runs_in_production
from ..config import PROJECT_ROOT, use_madrid_time
from ..storage import MediaStorage, MediaStorageError
from ..storage.permit_metrics import PermitFunnelStore
from ..storage.supabase_data import StorageUnavailable, UnknownUserError, documents_from_env
from ..dev import (
    DevPlatformStore,
    build_active_learning,
    build_deepmind_forecasts_payload,
    build_overview,
    build_pin_audit,
    build_rainfall_history,
    build_users_and_pins,
    capture_deepmind_snapshot,
    create_manual_deepmind_snapshot,
    rainfall_history_to_csv,
)
from ..dev.platform import list_all_admin_findings
from ..model.engine import (
    PERSONAL_LAYERS,
    BoletusEngine,
    MultiZoneEngine,
    OutOfCoverage,
    is_forecast_source,
    normalize_contour_step_m,
)
from ..model.suitability import is_off_season
from ..model.weekend import build_weekend
from ..model.findings import (
    SPOT_NOTES, FindingsStore, SupabaseFindingsStore, findings_version, reset_findings, set_findings,
)
from ..recolector import QuotaExceededError, RecolectorService, VisionUnavailable
from ..recolector.dates import today_madrid


MONTH_NAMES_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
WEEKDAYS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _calendar_rating(pct: float) -> str:
    if pct >= 70.0:
        return "optimo"
    if pct >= 35.0:
        return "favorable"
    return "bajo"


def _is_free_calendar_plan(plan_name: Any) -> bool:
    s = str(plan_name or "").lower().strip()
    if not s:
        return True
    return any(tok in s for tok in ("explorer", "free", "gratis", "básico", "basico"))


def _coords(raw_lon: Any, raw_lat: Any) -> Tuple[float, float]:
    try:
        lon, lat = float(raw_lon), float(raw_lat)
    except (TypeError, ValueError):
        raise ValueError("Falta el sitio, o las coordenadas no son válidas.") from None
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):  # neither NaN nor infinity get through
        raise ValueError("Falta el sitio, o las coordenadas no son válidas.")
    return lon, lat


def _yes_or_no(payload: Dict[str, Any], key: str, default: bool) -> bool:
    """`bool("false")` is True: a wasted trip would be saved as a finding."""
    value = payload.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"El campo «{key}» solo puede ser verdadero o falso.")
    return value


def _outing_day(raw: Any, *, spot: bool = False) -> str:
    """The day of an outing, never later than today. A spot marked while looking at the forecast gets today's date."""
    today = today_madrid()
    try:
        day = date.fromisoformat(str(raw)[:10]) if raw else today
    except ValueError:
        raise ValueError("La fecha debe tener el formato AAAA-MM-DD.") from None
    if day > today and not spot:
        raise ValueError("La fecha no puede ser posterior a hoy. Apunta la salida cuando la hayas hecho.")
    return min(day, today).isoformat()


def create_app(
    engine: Optional[object] = None,
    findings_store: Optional[FindingsStore] = None,
    account_store: Optional[AccountStore] = None,
    account_path: Optional[Path] = None,
    dev_store: Optional[DevPlatformStore] = None,
    recolector_service: Optional[RecolectorService] = None,
    auth_store: Optional[AuthStore] = None,
    account_manager: Optional[MultiUserAccountManager] = None,
    media_storage: Optional[MediaStorage] = None,
) -> Flask:
    use_madrid_time()
    require_production_secret()
    legal_owner = legal_pages.load_owner()
    if runs_in_production() and legal_pages.missing_fields(legal_owner):
        logging.getLogger(__name__).error(
            "Faltan datos del titular en config/legal_owner.json (%s): /privacidad y /aviso-legal salen incompletas.",
            ", ".join(legal_pages.missing_fields(legal_owner)))
    web_dir = PROJECT_ROOT / "web"
    app = Flask(__name__, static_folder=str(web_dir), static_url_path="/static")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    # None in development (local files); in production everything a user saves goes to Supabase
    documents = documents_from_env()
    store = findings_store
    if engine is not None:
        eng = engine
        if store is None:
            store = SupabaseFindingsStore(documents.rest) if documents is not None else (
                getattr(eng, "findings_store", None) or FindingsStore()
            )
            eng.findings_store = store
    else:
        store = store or (SupabaseFindingsStore(documents.rest) if documents is not None else FindingsStore())
        try:
            eng = MultiZoneEngine(findings_store=store)
        except Exception:
            eng = BoletusEngine(findings_store=store)
    acc_store = account_store or AccountStore(
        account_path=account_path, contacts=documents.rest if documents is not None else None,
    )
    media_store = media_storage or MediaStorage(local_root=acc_store.account_path.parent / "media")
    permit_funnel_store = PermitFunnelStore(
        local_path=acc_store.account_path.parent / "permit_funnel_metrics.json",
        documents=documents,
    )
    acc_manager = account_manager or MultiUserAccountManager(
        default_store=acc_store, documents=documents, media=media_store if documents is not None else None,
    )
    auth = auth_store or AuthStore(
        db_path=acc_store.account_path.parent / "auth.db",
        data_rest=documents.rest if documents is not None else None,
    )
    if documents is not None and auth.backend_name != "supabase":
        raise RuntimeError("Con BOLETARIA_STORAGE_BACKEND=supabase, el acceso de usuarios también debe ser Supabase.")
    d_store = dev_store or DevPlatformStore()
    rec_svc = recolector_service or RecolectorService(engine=eng, account_store=acc_store)
    user_rec_lock = threading.Lock()
    user_rec_svcs: "OrderedDict[str, RecolectorService]" = OrderedDict()
    MAX_USER_REC_SVCS = 256

    app.extensions["auth_store"] = auth
    app.extensions["account_manager"] = acc_manager
    app.extensions["media_storage"] = media_store

    def _env_flag(name: str, default: bool = False) -> bool:
        raw = os.environ.get(name)
        if raw is None:
            return default
        low = raw.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
        return default

    def _is_admin_or_webhook() -> bool:
        admin_secret = os.environ.get("BOLETARIA_ADMIN_KEY", "").strip()
        webhook_secret = os.environ.get("BOLETARIA_WEBHOOK_SECRET", "").strip()
        hdr_admin = request.headers.get("X-Boletaria-Admin-Key", "").strip()
        hdr_webhook = request.headers.get("X-Boletaria-Webhook-Secret", "").strip()
        if admin_secret and hdr_admin and hmac.compare_digest(admin_secret, hdr_admin):
            return True
        if webhook_secret and hdr_webhook and hmac.compare_digest(webhook_secret, hdr_webhook):
            return True
        return False

    # ------------------------------------------------------------------ personal calibration
    # Every request starts with the map everybody shares. Only the screens that call `_use_own_findings` add the
    # user's own. The calendar, whose percentages are saved for all users, and Recolector+, which sends its best
    # spots to Gemini, must never call it.
    findings_lock = threading.Lock()
    FINDINGS_CACHE_TTL_S = 120.0
    findings_by_user: "OrderedDict[str, Tuple[float, str, List[Dict[str, Any]]]]" = OrderedDict()

    @app.before_request
    def _start_with_the_shared_map():
        set_findings(None)

    @app.teardown_request
    def _forget_findings(_exc):
        reset_findings()

    def _bad_request(exc: ValueError) -> Tuple[Response, int]:
        code = getattr(exc, "code", None)
        return jsonify({"error": str(exc), **({"code": code} if code else {})}), 400

    def _invalidate_user_findings(uid: str) -> None:
        with findings_lock:
            findings_by_user.pop(uid, None)

    def _own_findings(uid: str) -> Tuple[str, List[Dict[str, Any]]]:
        """(version, records) of a user, always fresh."""
        if uid == "default" and documents is not None:
            return "", []  # visitors without an account share one user: nobody should see another's spots
        records = store.list_findings(user_id=uid)
        version = findings_version(uid, records)
        now_m = time.monotonic()
        with findings_lock:
            findings_by_user[uid] = (now_m, version, records)
            findings_by_user.move_to_end(uid)
            if len(findings_by_user) > 256:
                findings_by_user.popitem(last=False)
        return version, records

    def _use_own_findings(uid: str, version: Optional[str] = None) -> bool:
        """Adjust the rest of this request to the user's findings. A map tile names the version it expects, so the
        dozens of tiles of one view read the database once. Returns whether that version is the current one."""
        found: Optional[Tuple[str, List[Dict[str, Any]]]] = None
        if version:
            now_m = time.monotonic()
            with findings_lock:
                cached = findings_by_user.get(uid)
                if cached is not None and (now_m - cached[0]) < FINDINGS_CACHE_TTL_S:
                    found = (cached[1], cached[2])
        if found is None or found[0] != version:
            found = _own_findings(uid)
        set_findings(found[1])
        return found[0] == version

    @app.errorhandler(StorageUnavailable)
    @app.errorhandler(MediaStorageError)
    @app.errorhandler(AuthError)  # routes handle the user's own mistakes; what is left is Supabase not answering
    def _storage_unavailable(exc):
        app.logger.error("Datos de usuario no disponibles: %s", exc)
        return jsonify({"error": "Ahora mismo no podemos acceder a tus datos. No se ha perdido nada: "
                                 "inténtalo de nuevo en unos minutos."}), 503

    @app.errorhandler(VisionUnavailable)
    def _vision_unavailable(exc):
        return jsonify({"error": str(exc)}), 503

    @app.errorhandler(UnknownUserError)
    def _unknown_user(exc):
        return jsonify({"error": "Sesión inválida o cuenta eliminada.", "code": "ACCOUNT_GONE"}), 401

    @app.errorhandler(413)
    def _payload_too_large(_exc):
        return jsonify({
            "error": "El archivo o petición supera el límite máximo permitido de 20 MB.",
            "code": "PAYLOAD_TOO_LARGE",
        }), 413

    AUTH_COOKIE_NAME = "boletaria_token"
    RENEWED_TOKEN_HEADER = "X-Boletaria-Token"

    def _set_auth_cookie(resp: Response, token: str) -> Response:
        is_prod = runs_in_production()
        resp.set_cookie(
            AUTH_COOKIE_NAME,
            token,
            httponly=True,
            samesite="Lax",
            path="/",
            max_age=30 * 86400,
            secure=is_prod,
        )
        return resp

    def _clear_auth_cookie(resp: Response) -> Response:
        resp.delete_cookie(AUTH_COOKIE_NAME, path="/")
        return resp

    def _extract_auth_token_with_source() -> Tuple[Optional[str], Optional[str]]:
        raw = request.headers.get("Authorization", "").strip()
        if raw:
            parts = raw.split(None, 1)
            if len(parts) == 2 and parts[0].lower() == "bearer":
                return parts[1].strip(), "header"
            if raw.lower() == "bearer":
                return "", "header"
        cookie_tok = str(request.cookies.get(AUTH_COOKIE_NAME) or "").strip()
        if cookie_tok:
            return cookie_tok, "cookie"
        return None, None

    def _resolve_auth_context(
        *,
        require_auth: bool = False,
        allow_default_when_global_required: bool = False,
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]], Optional[Tuple[Any, int]]]:
        must_auth = require_auth or (
            not allow_default_when_global_required and _env_flag("BOLETARIA_REQUIRE_AUTH", False)
        )
        token, source = _extract_auth_token_with_source()
        if token is not None:
            if not token:
                if source == "cookie" and not must_auth:
                    return "default", None, None
                return None, None, (jsonify({"error": "Token Bearer inválido.", "code": "SESSION_EXPIRED"}), 401)
            try:
                claims = auth.verify_token(token)
            except InvalidTokenError as exc:
                if source == "cookie" and not must_auth:
                    return "default", None, None
                return None, None, (jsonify({"error": str(exc), "code": "SESSION_EXPIRED"}), 401)
            uid = str(claims["user_id"])
            if claims.get("_verified_by") == "boletaria" and auth.get_user_by_id(uid) is None:
                if source == "cookie" and not must_auth:
                    return "default", None, None
                return None, None, (jsonify({"error": "Sesión inválida o cuenta eliminada.", "code": "ACCOUNT_GONE"}), 401)
            return uid, claims, None

        if must_auth:
            return None, None, (jsonify({"error": "Se requiere iniciar sesión (Bearer JWT)."}), 401)
        return "default", None, None

    def _current_user_id(*, require_auth: bool = False) -> Tuple[Optional[str], Optional[Tuple[Any, int]]]:
        uid, _, err = _resolve_auth_context(require_auth=require_auth)
        return uid, err

    def _compute_access_for_user(
        uid: str,
        claims: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, bool]:
        plan_locked = _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False)
        priv = {"can_view_investors": False, "can_view_technology": False}
        if claims is not None and uid and uid != "default":
            email = ""
            signed_in = False
            if claims.get("_verified_by") == "supabase":
                email = str(claims.get("email") or "").strip()
                if not email:
                    email = str(_user_account_store(uid).get_user().get("email") or "").strip()
                signed_in = bool(email)
            else:
                u_rec = _user_account_store(uid).get_user()
                signed_in = bool(u_rec.get("signed_in"))
                if signed_in:
                    auth_user = auth.get_user_by_id(uid)
                    email = str(
                        (auth_user or {}).get("email")
                        or u_rec.get("email")
                        or claims.get("email")
                        or ""
                    ).strip()
            if signed_in and email:
                priv = get_privileged_access(email)
        return {
            "can_view_investors": bool(priv["can_view_investors"]),
            "can_view_technology": bool(priv["can_view_technology"]),
            "plan_locked": plan_locked,
        }

    def _current_user_access() -> Dict[str, bool]:
        uid, claims, err = _resolve_auth_context(allow_default_when_global_required=True)
        if err is not None or not uid:
            return {
                "can_view_investors": False,
                "can_view_technology": False,
                "plan_locked": _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False),
            }
        return _compute_access_for_user(uid, claims)

    def _build_account_payload(
        uid: str,
        claims: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        u_acc = _user_account_store(uid)
        payload = u_acc.build_payload(store.list_findings(user_id=uid))
        payload["access"] = _compute_access_for_user(uid, claims)
        return payload

    def _render_restricted_response(next_path: str, section_label: str) -> Response:
        safe_next = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/"
        login_href = "/login?next=" + _url_quote(safe_next, safe="/")
        sec_escaped = _html_escape(section_label)
        html_body = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Acceso restringido — Boletaria</title>
  <style>
    :root {{
      --moss-top: #3B5B46;
      --moss-bottom: #2C4635;
      --ivory: #F5F0E6;
      --ivory-muted: rgba(245, 240, 230, 0.78);
      --chestnut: #A66037;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: var(--ivory);
      background: linear-gradient(180deg, var(--moss-top) 0%, var(--moss-bottom) 100%);
    }}
    .card {{
      width: 100%;
      max-width: 480px;
      padding: 36px 32px;
      border-radius: 20px;
      background: rgba(18, 30, 23, 0.36);
      border: 1px solid rgba(245, 240, 230, 0.16);
      box-shadow: 0 24px 64px rgba(10, 20, 14, 0.35);
      text-align: center;
      backdrop-filter: blur(12px);
    }}
    .brand {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 30px;
      letter-spacing: -0.02em;
      color: var(--ivory);
      margin-bottom: 18px;
    }}
    .brand .dot-i {{
      position: relative;
      display: inline-block;
    }}
    .lock-badge {{
      width: 52px;
      height: 52px;
      margin: 0 auto 18px;
      border-radius: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: rgba(245, 240, 230, 0.10);
      border: 1px solid rgba(245, 240, 230, 0.20);
      color: var(--ivory);
    }}
    .kicker {{
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: #D7B48E;
      margin-bottom: 10px;
    }}
    h1 {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 24px;
      line-height: 1.25;
      font-weight: 600;
      margin-bottom: 14px;
    }}
    p {{
      font-size: 15px;
      line-height: 1.55;
      color: var(--ivory-muted);
      margin-bottom: 26px;
    }}
    .actions {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .btn-primary {{
      display: inline-block;
      padding: 13px 20px;
      border-radius: 12px;
      background: var(--ivory);
      color: #1F3527;
      font-weight: 700;
      font-size: 14px;
      text-decoration: none;
    }}
    .btn-primary:hover {{
      background: #FFFDF8;
    }}
    .btn-secondary {{
      display: inline-block;
      padding: 12px 20px;
      border-radius: 12px;
      background: transparent;
      color: var(--ivory);
      border: 1px solid rgba(245, 240, 230, 0.28);
      font-weight: 600;
      font-size: 14px;
      text-decoration: none;
    }}
    .btn-secondary:hover {{
      background: rgba(245, 240, 230, 0.08);
    }}
  </style>
</head>
<body>
  <main class="card">
    <div class="brand">Boletar<span class="dot-i">i</span>a</div>
    <div class="lock-badge" aria-hidden="true">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <rect x="4" y="11" width="16" height="10" rx="2"></rect>
        <path d="M8 11V7a4 4 0 0 1 8 0v4"></path>
      </svg>
    </div>
    <div class="kicker">Sección {sec_escaped}</div>
    <h1>Acceso restringido — Contenido confidencial de Boletaria</h1>
    <p>Esta documentación está reservada a cuentas autorizadas. Inicia sesión con un correo habilitado para continuar o vuelve al inicio de Boletaria.</p>
    <div class="actions">
      <a class="btn-primary" href="{login_href}">Iniciar sesión con cuenta autorizada</a>
      <a class="btn-secondary" href="/">Volver al inicio</a>
    </div>
  </main>
</body>
</html>"""
        return Response(
            html_body,
            status=403,
            mimetype="text/html; charset=utf-8",
            headers={"Cache-Control": "no-store"},
        )

    def _user_account_store(uid: str) -> AccountStore:
        return acc_manager.get_store(uid)

    def _user_recolector_service(uid: str) -> RecolectorService:
        if not uid or uid == "default":
            return rec_svc
        safe_uid = acc_manager.safe_user_id(uid)
        evicted: Optional[RecolectorService] = None
        with user_rec_lock:
            existing = user_rec_svcs.get(safe_uid)
            if existing is not None:
                user_rec_svcs.move_to_end(safe_uid)
                return existing
            u_store = acc_manager.get_store(uid)
            u_usage = acc_manager.user_assets_dir(uid) / "recolector_usage.json"
            svc = RecolectorService(
                engine=eng,
                account_store=u_store,
                usage_path=u_usage,
                checkpoint_path=getattr(rec_svc, "checkpoint_path", None),
                usage_documents=documents,
                user_id=uid,
            )
            user_rec_svcs[safe_uid] = svc
            user_rec_svcs.move_to_end(safe_uid)
            if len(user_rec_svcs) > MAX_USER_REC_SVCS:
                _, evicted = user_rec_svcs.popitem(last=False)
        if evicted is not None:
            try:
                evicted._shutdown_vision_worker()
            except Exception:
                pass
        return svc

    def _sync_account_for_auth_user(
        auth_user: Dict[str, Any],
        *,
        is_register: bool = False,
        avatar_id: Optional[str] = None,
        favorite_zone: Optional[str] = None,
        favorite_species: Optional[str] = None,
        adult: bool = False,
    ) -> Dict[str, Any]:
        uid = auth_user["user_id"]
        u_store = acc_manager.get_store(uid)
        if is_register:
            u_store.register(
                name=auth_user.get("name") or auth_user["email"].split("@", 1)[0],
                email=auth_user["email"],
                avatar_id=avatar_id,
                favorite_zone=favorite_zone,
                favorite_species=favorite_species,
                preserve_plan=True,
                preserve_email=True,
            )
        else:
            u_store.login(
                email=auth_user["email"],
                name=auth_user.get("name") or None,
                avatar_id=avatar_id,
                preserve_email=True,
            )
        if adult:
            u_store.confirm_adult()
        return u_store.build_payload(store.list_findings(user_id=uid))

    @app.after_request
    def _add_cors_headers(resp: Response) -> Response:
        resp.headers.setdefault("Access-Control-Allow-Origin", "*")
        resp.headers.setdefault(
            "Access-Control-Allow-Headers",
            "Content-Type, Authorization, Accept, X-Requested-With, X-Boletaria-Admin-Key",
        )
        resp.headers.setdefault("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        if resp.status_code == 200:
            path_low = request.path.lower()
            if path_low.startswith("/static/vendor/"):
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif path_low.startswith("/static/") and not path_low.startswith("/static/docs/") and path_low != "/static/dev.js":
                if request.args.get("v"):
                    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                elif path_low.startswith("/static/images/"):
                    resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp

    def _has_dev_access(path: str = "") -> bool:
        if _is_admin_or_webhook():
            return True
        access = _current_user_access()
        # An investor sees the console, but nobody's spots
        about_people = path.startswith(("/api/dev/users-pins", "/api/dev/pin-audit", "/api/dev/internal-pins", "/api/dev/active-learning"))
        return bool(access["can_view_technology"] or access["can_view_investors"] and not about_people)

    inspect_rl_lock = threading.Lock()
    inspect_rl_buckets: Dict[str, deque] = {}
    INSPECT_RL_WINDOW_S = 60.0
    try:
        INSPECT_RL_MAX_REQ = max(1, int(os.environ.get("BOLETARIA_INSPECT_RATE_LIMIT", "45")))
    except ValueError:
        INSPECT_RL_MAX_REQ = 45

    def _check_inspect_rate_limit(uid: str) -> Optional[Tuple[Any, int]]:
        fwd = str(request.headers.get("X-Forwarded-For") or "").rsplit(",", 1)[-1].strip()
        client_ip = fwd or str(request.remote_addr or "local")
        bucket_key = f"{uid}:{client_ip}"
        now = time.monotonic()
        cutoff = now - INSPECT_RL_WINDOW_S
        with inspect_rl_lock:
            q = inspect_rl_buckets.get(bucket_key)
            if q is None:
                if len(inspect_rl_buckets) > 2048:
                    stale = [k for k, dq in inspect_rl_buckets.items() if not dq or dq[-1] < cutoff]
                    for k in stale:
                        inspect_rl_buckets.pop(k, None)
                q = deque()
                inspect_rl_buckets[bucket_key] = q
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= INSPECT_RL_MAX_REQ:
                retry_after = max(1, int(math.ceil(q[0] + INSPECT_RL_WINDOW_S - now)))
                resp = jsonify({
                    "error": "Demasiadas consultas en poco tiempo. Espera unos segundos e inténtalo de nuevo.",
                    "code": "RATE_LIMITED",
                    "retry_after_s": retry_after,
                })
                resp.headers["Retry-After"] = str(retry_after)
                return resp, 429
            q.append(now)
        return None

    def _is_dev_mode() -> bool:
        return not runs_in_production()

    def _is_private_gate_enabled() -> bool:
        raw = os.environ.get("BOLETARIA_PRIVATE_GATE")
        if raw is not None and raw.strip() != "":
            low = raw.strip().lower()
            if low in ("1", "true", "yes", "on"):
                return True
            if low in ("0", "false", "no", "off"):
                return False
        return not _is_dev_mode()

    def _is_authenticated_request() -> bool:
        if _is_admin_or_webhook():
            return True
        uid, _, err = _resolve_auth_context(require_auth=True)
        return err is None and bool(uid) and uid != "default"

    def _is_private_gate_public_path(path_low: str) -> bool:
        if path_low.startswith("/static/docs/"):
            return False
        if path_low in (
            "/cuenta",
            "/cuenta.html",
            "/privacidad",
            "/aviso-legal",
            "/api/health",
            "/api/account/logout",
            "/manifest.webmanifest",
            "/sw.js",
            "/robots.txt",
        ):
            return True
        if path_low.startswith(
            (
                "/api/auth/",
                "/static/",
                "/assets/",
                "/favicon",
                "/icon",
                "/.well-known/",
            )
        ):
            return True
        return False

    @app.before_request
    def _handle_cors_preflight():
        if request.method == "OPTIONS":
            resp = app.make_default_options_response()
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, Authorization, Accept, X-Requested-With, X-Boletaria-Admin-Key"
            )
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            resp.headers["Access-Control-Max-Age"] = "86400"
            return resp
        max_len = app.config.get("MAX_CONTENT_LENGTH")
        if max_len is not None and request.content_length is not None and request.content_length > max_len:
            return jsonify({
                "error": "El archivo o petición supera el límite máximo permitido de 20 MB.",
                "code": "PAYLOAD_TOO_LARGE",
            }), 413
        req_path_low = request.path.lower()
        if req_path_low.startswith("/static/") and req_path_low.endswith(".html"):
            return jsonify({"error": "Recurso no disponible directamente."}), 404
        if _is_private_gate_enabled() and not _is_private_gate_public_path(req_path_low):
            if not _is_authenticated_request():
                if req_path_low.startswith("/api/") or req_path_low.startswith("/tiles/"):
                    _, _, err = _resolve_auth_context(require_auth=True)
                    why = (err[0].get_json() or {}).get("code") if err else None  # expired, or the account is gone
                    return jsonify({"error": "authentication_required", **({"code": why} if why else {})}), 401
                raw_path = request.path or "/"
                invite = request.args.get("invite") or ""
                if raw_path in ("/login", "/acceso") and invite:
                    # Somebody invited comes to open an account: the only page a valid code opens
                    if _too_many_attempts() is not None:
                        return redirect("/cuenta?invitacion=espera", code=302)
                    if _is_valid_invite_code(invite):
                        page = login_page()
                        page.headers["Cache-Control"] = "no-store"
                        return page
                    login_throttle.failed("", _client_address())
                    return redirect("/cuenta?invitacion=no-valida", code=302)
                if raw_path in ("/", "/cuenta", "/cuenta.html", "/login", "/acceso"):
                    return redirect("/cuenta", code=302)
                if raw_path.startswith("/") and not raw_path.startswith("//"):
                    return redirect(f"/cuenta?next={_url_quote(raw_path, safe='/_-.~')}", code=302)
                return redirect("/cuenta", code=302)
        if req_path_low == "/static/dev.js":
            if not _has_dev_access():
                return jsonify({"error": "Acceso restringido — Contenido confidencial de Boletaria."}), 403
        if req_path_low == "/dev" or req_path_low.startswith("/api/dev/"):
            if not _has_dev_access(req_path_low):
                if req_path_low.startswith("/api/"):
                    return jsonify({"error": "Acceso restringido — Consola interna de Boletaria."}), 403
                return _render_restricted_response(request.path, "Desarrollo interno")
        if request.path.startswith("/static/docs/"):
            rel_doc = request.path[len("/static/docs/"):].lstrip("/").lower()
            if rel_doc != "boletaria_compromiso_sostenibilidad.pdf":
                access = _current_user_access()
                if "plan_negocio" in rel_doc or "negocio" in rel_doc or "inversor" in rel_doc:
                    allowed = access["can_view_investors"]
                    section = "Inversores"
                elif "paper" in rel_doc or "modelo" in rel_doc or "tecnolog" in rel_doc:
                    allowed = access["can_view_technology"]
                    section = "Tecnología"
                else:
                    allowed = access["can_view_investors"] or access["can_view_technology"]
                    section = "Documentación confidencial"
                if not allowed:
                    accept = request.headers.get("Accept", "")
                    if "application/json" in accept and "text/html" not in accept:
                        return jsonify({"error": "Acceso restringido — Contenido confidencial de Boletaria."}), 403
                    return _render_restricted_response(request.path, section)
        return None

    @app.route("/", methods=["GET"])
    def index():
        return send_from_directory(str(web_dir), "landing.html")

    @app.route("/login", methods=["GET"])
    @app.route("/acceso", methods=["GET"])
    def login_page():
        return send_from_directory(str(web_dir), "login.html")

    @app.route("/mapa", methods=["GET"])
    @app.route("/studio", methods=["GET"])
    def mapa():
        return send_from_directory(str(web_dir), "index.html")

    @app.route("/ayuda", methods=["GET"])
    def ayuda():
        return send_from_directory(str(web_dir), "ayuda.html")

    @app.route("/explorador", methods=["GET"])
    @app.route("/ayuda/especies", methods=["GET"])
    @app.route("/ayuda/hospedadores", methods=["GET"])
    def ayuda_especies():
        return send_from_directory(str(web_dir), "ayuda_especies.html")

    @app.route("/ayuda/modelo", methods=["GET"])
    def ayuda_modelo():
        if not _current_user_access()["can_view_technology"]:
            return _render_restricted_response("/ayuda/modelo", "Tecnología")
        return send_from_directory(str(web_dir), "ayuda_modelo.html")

    @app.route("/ayuda/boletaculo-privado", methods=["GET"])
    def ayuda_privado():
        return send_from_directory(str(web_dir), "ayuda_privado.html")

    @app.route("/ayuda/microclima-3d", methods=["GET"])
    def ayuda_microclima():
        return send_from_directory(str(web_dir), "ayuda_microclima.html")

    @app.route("/ayuda/evolucion", methods=["GET"])
    def ayuda_evolucion_legacy():
        return redirect("/ayuda/evolucion-10-dias", code=301)

    @app.route("/ayuda/evolucion-10-dias", methods=["GET"])
    def ayuda_evolucion():
        return send_from_directory(str(web_dir), "ayuda_evolucion.html")

    @app.route("/negocio", methods=["GET"])
    def negocio():
        if not _current_user_access()["can_view_investors"]:
            return _render_restricted_response("/negocio", "Inversores")
        return send_from_directory(str(web_dir), "negocio.html")

    @app.route("/qa", methods=["GET"])
    def qa():
        return send_from_directory(str(web_dir), "qa.html")

    @app.route("/compromiso", methods=["GET"])
    def compromiso():
        return send_from_directory(str(web_dir), "compromiso.html")

    @app.route("/planes", methods=["GET"])
    def planes():
        return send_from_directory(str(web_dir), "planes.html")

    @app.route("/cuenta", methods=["GET"])
    @app.route("/cuenta.html", methods=["GET"])
    def cuenta():
        if _is_private_gate_enabled() and not _is_authenticated_request():
            html = (web_dir / "cuenta.html").read_text(encoding="utf-8")
            html = html.replace("<body>", '<body class="private-gate-locked">', 1)
            resp = Response(html, mimetype="text/html; charset=utf-8")
            resp.headers["Cache-Control"] = "no-store"
            return resp
        return send_from_directory(str(web_dir), "cuenta.html")

    @app.route("/privacidad", methods=["GET"])
    def privacy_page():
        locked = _is_private_gate_enabled() and not _is_authenticated_request()
        resp = Response(
            legal_pages.render(web_dir / "privacidad.html", legal_owner, locked=locked),
            mimetype="text/html; charset=utf-8",
        )
        if locked:
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/aviso-legal", methods=["GET"])
    def legal_notice_page():
        locked = _is_private_gate_enabled() and not _is_authenticated_request()
        resp = Response(
            legal_pages.render(web_dir / "aviso_legal.html", legal_owner, locked=locked),
            mimetype="text/html; charset=utf-8",
        )
        if locked:
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/finde", methods=["GET"])
    def weekend_page():
        return send_from_directory(str(web_dir), "finde.html")

    weekend_lock = threading.Lock()
    weekend_cache: Dict[str, Any] = {}
    WEEKEND_TTL_S = 3 * 3600.0
    WEEKEND_RETRY_S = 600.0  # some comarca had no forecast: ask again soon

    @app.route("/api/weekend", methods=["GET"])
    def weekend():
        """The same for everybody: no personal spots and no percentages."""
        today = date.today()
        with weekend_lock:  # one visitor computes it, the rest wait for that answer
            hit = weekend_cache.get("hit")
            ttl = WEEKEND_TTL_S if hit and hit[2].get("all_from_forecast", True) else WEEKEND_RETRY_S
            if not hit or hit[0] != today or time.monotonic() - hit[1] > ttl:
                engines = eng.engines if isinstance(eng, MultiZoneEngine) else {
                    str(getattr(eng.cfg, "zone_id", None) or VALID_ZONES[0]): eng}
                hit = weekend_cache["hit"] = (today, time.monotonic(), build_weekend(engines, today))
        return jsonify(hit[2])

    @app.route("/recolector", methods=["GET"])
    def recolector_page():
        return send_from_directory(str(web_dir), "recolector.html")

    @app.route("/recolector-plus", methods=["GET"])
    def recolector_plus_showcase():
        return send_from_directory(str(web_dir), "recolector_plus.html")

    @app.route("/tutoriales", methods=["GET"])
    @app.route("/tutoriales.html", methods=["GET"])
    def tutoriales():
        return redirect("/ayuda", code=301)

    @app.route("/contacto", methods=["GET"])
    def contacto():
        return send_from_directory(str(web_dir), "contacto.html")

    @app.route("/spot-2027", methods=["GET"])
    def spot_2027():
        return send_from_directory(str(web_dir), "spot_2027.html")

    @app.route("/api/contact", methods=["POST"])
    def api_contact():
        payload = request.get_json(silent=True) or {}
        uid, claims, err = _resolve_auth_context(allow_default_when_global_required=True)
        contact_uid: Optional[str] = (
            uid if (err is None and claims is not None and uid and uid != "default") else None
        )
        try:
            saved = acc_store.save_contact_message(
                name=payload.get("name", ""),
                email=payload.get("email", ""),
                topic=payload.get("topic", "general"),
                subject=payload.get("subject", "Consulta Boletaria"),
                message=payload.get("message", ""),
                metadata=payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {},
                user_id=contact_uid,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({
            "status": "ok",
            "ticket_id": saved["id"],
            "created_at": saved["created_at"],
            "message": "Mensaje registrado correctamente. Nuestro equipo revisará tu consulta.",
        }), 201

    @app.route("/manifest.webmanifest", methods=["GET"])
    def pwa_manifest():
        resp = send_from_directory(str(web_dir), "manifest.webmanifest", mimetype="application/manifest+json")
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.route("/sw.js", methods=["GET"])
    def pwa_service_worker():
        resp = send_from_directory(str(web_dir), "sw.js", mimetype="application/javascript")
        resp.headers["Service-Worker-Allowed"] = "/"
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return resp

    # ------------------------------------------------------------ Universal Links / App Links
    @app.route("/.well-known/apple-app-site-association", methods=["GET"])
    def apple_app_site_association():
        team_id = (
            os.environ.get("BOLETARIA_APPLE_TEAM_ID")
            or os.environ.get("APPLE_TEAM_ID")
            or os.environ.get("TEAM_ID")
            or "TEAMID0000"
        ).strip()
        bundle_id = "es.boletaria.app"
        app_id = f"{team_id}.{bundle_id}"
        payload = {
            "applinks": {
                "apps": [],
                "details": [
                    {
                        "appID": app_id,
                        "appIDs": [app_id],
                        "paths": ["/studio*", "/mapa*"],
                        "components": [
                            {"/": "/studio*"},
                            {"/": "/mapa*"},
                        ],
                    }
                ],
            }
        }
        return Response(
            json.dumps(payload, ensure_ascii=False),
            mimetype="application/json",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.route("/.well-known/assetlinks.json", methods=["GET"])
    def android_assetlinks():
        raw_sha = os.environ.get("BOLETARIA_ANDROID_SHA256", "").strip()
        fingerprints = [fp.strip() for fp in raw_sha.split(",") if fp.strip()] if raw_sha else []
        payload = [
            {
                "relation": ["delegate_permission/common.handle_all_urls"],
                "target": {
                    "namespace": "android_app",
                    "package_name": "es.boletaria.app",
                    "sha256_cert_fingerprints": fingerprints,
                },
            }
        ]
        return Response(
            json.dumps(payload, ensure_ascii=False),
            mimetype="application/json",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    # ------------------------------------------------------------ Multi-user Auth (JWT)
    def _is_invite_only_registration() -> bool:
        raw = str(os.environ.get("BOLETARIA_INVITE_ONLY", "1") or "1").strip().lower()
        return raw not in {"0", "false", "no", "off"}

    def _valid_invite_codes() -> set:
        raw = str(os.environ.get("BOLETARIA_INVITE_CODES", "") or "")
        return {c.strip().lower() for c in raw.split(",") if c.strip()}

    def _is_valid_invite_code(code: Optional[str]) -> bool:
        clean = str(code or "").strip().lower()
        if not clean:
            return False
        return any(hmac.compare_digest(clean.encode(), known.encode()) for known in _valid_invite_codes())

    login_throttle = LoginThrottle()

    def _client_address() -> str:
        # Google appends the real address at the end; whatever comes before is written by the visitor
        return str(request.headers.get("X-Forwarded-For") or "").rsplit(",", 1)[-1].strip() or str(request.remote_addr or "local")

    def _too_many_attempts(email: Any = "") -> Optional[Tuple[Any, int]]:
        wait = login_throttle.retry_after(email, _client_address())
        if not wait:
            return None
        resp = jsonify({
            "error": f"Demasiados intentos seguidos. Prueba de nuevo dentro de {max(1, round(wait / 60))} min.",
            "code": "RATE_LIMITED",
            "retry_after_s": wait,
        })
        resp.headers["Retry-After"] = str(wait)
        return resp, 429

    @app.route("/api/auth/invite", methods=["GET"])
    def auth_invite_check():
        code = request.args.get("code") or request.args.get("invite") or ""
        invite_only = _is_invite_only_registration()
        if code and invite_only:
            blocked = _too_many_attempts()
            if blocked is not None:
                return blocked
        valid = (not invite_only) or _is_valid_invite_code(code)
        if code and not valid:
            login_throttle.failed("", _client_address())
        return jsonify({
            "invite_only": invite_only,
            "valid": valid,
            "private_gate": _is_private_gate_enabled(),
            "google_dev_login": _is_dev_mode(),
        })

    def _check_new_account(payload: Dict[str, Any], email: Any) -> None:
        """Who may open an account: somebody invited, if registration is closed, and always somebody of age."""
        if _is_invite_only_registration():
            priv = get_privileged_access(str(email or ""))
            invited = _is_valid_invite_code(payload.get("invite_code") or payload.get("invite") or "")
            if not (invited or priv["can_view_investors"] or priv["can_view_technology"]):
                raise InviteRequiredError()
        if payload.get("adult") is not True:
            raise AdultRequiredError()

    def _refuse_new_account(exc: AuthError) -> Tuple[Any, int]:
        if isinstance(exc, AdultRequiredError):
            return jsonify({"error": str(exc), "code": "ADULT_REQUIRED"}), 400
        login_throttle.failed("", _client_address())  # guessing invitation codes
        return jsonify({"error": str(exc), "code": "INVITE_REQUIRED"}), 403

    @app.route("/api/auth/register", methods=["POST"])
    def auth_register():
        payload = request.get_json(silent=True) or {}
        blocked = _too_many_attempts()
        if blocked is not None:
            return blocked
        try:
            _check_new_account(payload, payload.get("email"))
            user = auth.register_email(
                email=payload.get("email", ""),
                password=payload.get("password", ""),
                name=payload.get("name"),
            )
            account_payload = _sync_account_for_auth_user(
                user,
                is_register=True,
                avatar_id=payload.get("avatar_id"),
                favorite_zone=payload.get("favorite_zone"),
                favorite_species=payload.get("favorite_species"),
                adult=True,
            )
        except (InviteRequiredError, AdultRequiredError) as exc:
            return _refuse_new_account(exc)
        except EmailAlreadyExistsError as exc:
            return jsonify({"error": str(exc)}), 409
        except (AuthError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        token = auth.issue_token(user)
        access = _compute_access_for_user(
            user["user_id"],
            {"user_id": user["user_id"], "email": user.get("email", ""), "_verified_by": "boletaria"},
        )
        account_payload["access"] = access
        resp = make_response(jsonify({
            "access_token": token,
            "token_type": "bearer",
            "user_id": user["user_id"],
            "user": user,
            "access": access,
            "account": account_payload,
        }), 201)
        return _set_auth_cookie(resp, token)

    @app.route("/api/auth/login", methods=["POST"])
    def auth_login():
        payload = request.get_json(silent=True) or {}
        blocked = _too_many_attempts(payload.get("email"))
        if blocked is not None:
            return blocked
        try:
            user = auth.login_email(
                email=payload.get("email", ""),
                password=payload.get("password", ""),
            )
            account_payload = _sync_account_for_auth_user(user, is_register=False)
        except InvalidCredentialsError as exc:
            login_throttle.failed(payload.get("email"), _client_address())
            return jsonify({"error": str(exc)}), 401
        except (AuthError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        login_throttle.succeeded(payload.get("email"))
        token = auth.issue_token(user)
        access = _compute_access_for_user(
            user["user_id"],
            {"user_id": user["user_id"], "email": user.get("email", ""), "_verified_by": "boletaria"},
        )
        account_payload["access"] = access
        resp = make_response(jsonify({
            "access_token": token,
            "token_type": "bearer",
            "user_id": user["user_id"],
            "user": user,
            "access": access,
            "account": account_payload,
        }), 200)
        return _set_auth_cookie(resp, token)

    @app.route("/api/auth/google", methods=["POST"])
    def auth_google():
        payload = request.get_json(silent=True) or {}
        # Only the address counts here: the email in the request is whatever the caller typed
        blocked = _too_many_attempts()
        if blocked is not None:
            return blocked

        try:
            user = auth.login_google(
                id_token=payload.get("id_token") or payload.get("idToken"),
                email=payload.get("email"),
                name=payload.get("name"),
                before_opening=lambda verified_email: _check_new_account(payload, verified_email),
            )
            account_payload = _sync_account_for_auth_user(user, is_register=False, adult=payload.get("adult") is True)
        except (InviteRequiredError, AdultRequiredError) as exc:
            return _refuse_new_account(exc)
        except InvalidCredentialsError as exc:
            login_throttle.failed("", _client_address())
            return jsonify({"error": str(exc)}), 401
        except (AuthError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        login_throttle.succeeded(user.get("email"))
        token = auth.issue_token(user)
        access = _compute_access_for_user(
            user["user_id"],
            {"user_id": user["user_id"], "email": user.get("email", ""), "_verified_by": "boletaria"},
        )
        account_payload["access"] = access
        resp = make_response(jsonify({
            "access_token": token,
            "token_type": "bearer",
            "user_id": user["user_id"],
            "user": user,
            "access": access,
            "account": account_payload,
        }), 200)
        return _set_auth_cookie(resp, token)

    @app.route("/api/auth/me", methods=["GET"])
    def auth_me():
        uid, claims, err = _resolve_auth_context(require_auth=True)
        if err is not None:
            return err
        assert uid is not None
        user_rec = auth.get_user_by_id(uid)
        if user_rec is None:
            if claims and claims.get("_verified_by") == "supabase":
                user_rec = {
                    "user_id": uid,
                    "email": str(claims.get("email") or ""),
                    "name": str(
                        (claims.get("user_metadata") or {}).get("name")
                        if isinstance(claims.get("user_metadata"), dict)
                        else claims.get("name") or ""
                    ),
                    "provider": "supabase",
                }
            else:
                return jsonify({"error": "Usuario no encontrado."}), 401
        account_payload = _build_account_payload(uid, claims)
        return jsonify({
            "user_id": uid,
            "email": user_rec.get("email", ""),
            "name": user_rec.get("name", ""),
            "provider": user_rec.get("provider", "email"),
            "access": account_payload["access"],
            "account": account_payload,
        }), 200

    @app.route("/api/auth/account", methods=["DELETE"])
    def auth_delete_account():
        uid, claims, err = _resolve_auth_context(require_auth=True)
        if err is not None:
            return err
        assert uid is not None
        if uid == "default":
            return jsonify({"error": "No se puede eliminar la cuenta local por defecto."}), 400
        # The login goes last: if something fails halfway, the user can still come back and try again
        store.delete_user_findings(uid)
        acc_manager.delete_user(uid)
        auth.delete_user(uid)
        safe_uid = acc_manager.safe_user_id(uid)
        with user_rec_lock:
            removed_svc = user_rec_svcs.pop(safe_uid, None)
        if removed_svc is not None:
            try:
                removed_svc._shutdown_vision_worker()
            except Exception:
                pass
        _invalidate_user_findings(uid)
        resp = make_response(jsonify({"deleted": True, "user_id": uid}), 200)
        return _clear_auth_cookie(resp)

    # ------------------------------------------------------------ Push Tokens & Calendar Watches
    @app.route("/api/notifications/register", methods=["POST"])
    def notifications_register():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        payload = request.get_json(silent=True) or {}
        try:
            saved = auth.register_push_token(
                user_id=uid,
                token=payload.get("token", ""),
                platform=payload.get("platform", ""),
                prefs=payload.get("prefs") if isinstance(payload.get("prefs"), dict) else None,
            )
        except (AuthError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"registered": True, "push_token": saved}), 200

    @app.route("/api/notifications/watches", methods=["GET"])
    def notifications_list_watches():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        return jsonify({"watches": auth.list_watches(uid)}), 200

    @app.route("/api/notifications/watches", methods=["POST"])
    def notifications_add_watch():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        payload = request.get_json(silent=True) or {}
        watch_date = payload.get("date") or payload.get("watch_date") or ""
        zone_id = payload.get("zone_id") or payload.get("zone") or ""
        species = payload.get("species") or ""
        label = payload.get("label") or ""
        try:
            watch = auth.add_watch(
                user_id=uid,
                watch_date=str(watch_date),
                zone_id=str(zone_id),
                species=str(species),
                label=str(label),
            )
        except (AuthError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"watch": watch, "watches": auth.list_watches(uid)}), 201

    @app.route("/api/notifications/watches/<watch_date>", methods=["DELETE"])
    def notifications_delete_watch(watch_date: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        zone_id = (request.args.get("zone_id") or request.args.get("zone") or "").strip() or None
        species = (request.args.get("species") or "").strip() or None
        auth.remove_watch(user_id=uid, watch_date=watch_date, zone_id=zone_id, species=species)
        return jsonify({"deleted": True, "watches": auth.list_watches(uid)}), 200

    def _resolve_custom_zone_param(
        req_zone_id: Optional[str],
        user_acc: Optional[AccountStore] = None,
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]], Optional[Tuple[float, float, float]]]:
        """If `req_zone_id` is a saved custom favorite zone (`cz-...`), return (base_zone_id, custom_zone, circle)."""
        zid = str(req_zone_id or "").strip() or None
        if not zid:
            return None, None, None
        target_acc = user_acc or acc_store
        cz = target_acc.get_custom_zone(zid)
        if cz:
            base_id = str(cz.get("base_zone_id") or VALID_ZONES[0])
            circle = (float(cz["center_lon"]), float(cz["center_lat"]), float(cz["radius_km"]))
            return base_id, cz, circle
        return zid, None, None

    @app.route("/api/account", methods=["GET"])
    def get_account():
        uid, claims, err = _resolve_auth_context()
        if err is not None:
            return err
        assert uid is not None
        resp = make_response(jsonify(_build_account_payload(uid, claims)))
        resp.headers["Cache-Control"] = "no-store"
        fresh = auth.renewed_token(claims) if claims else None
        if fresh:
            resp.headers[RENEWED_TOKEN_HEADER] = fresh  # the phone and the browser keep it in place of the old one
            _set_auth_cookie(resp, fresh)
        return resp

    @app.route("/api/account/login", methods=["POST"])
    def account_login():
        uid, claims, err = _resolve_auth_context()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        is_authenticated = claims is not None and uid != "default"
        req_email = payload.get("email", "")
        if is_authenticated:
            existing_email = str(
                u_acc.get_user().get("email")
                or (auth.get_user_by_id(uid) or {}).get("email")
                or claims.get("email")
                or ""
            ).strip()
            if existing_email:
                req_email = existing_email
        try:
            u_acc.login(
                email=req_email,
                name=payload.get("name"),
                avatar_id=payload.get("avatar_id"),
                preserve_email=is_authenticated,
            )
            return jsonify(_build_account_payload(uid, claims))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/register", methods=["POST"])
    def account_register():
        uid, claims, err = _resolve_auth_context()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        is_authenticated = claims is not None and uid != "default"
        plan_locked = _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook()
        req_email = payload.get("email", "")
        if is_authenticated:
            existing_email = str(
                u_acc.get_user().get("email")
                or (auth.get_user_by_id(uid) or {}).get("email")
                or claims.get("email")
                or ""
            ).strip()
            if existing_email:
                req_email = existing_email
        try:
            u_acc.register(
                name=payload.get("name", ""),
                email=req_email,
                avatar_id=payload.get("avatar_id"),
                favorite_zone=payload.get("favorite_zone"),
                favorite_species=payload.get("favorite_species"),
                preserve_plan=(plan_locked or is_authenticated),
                preserve_email=is_authenticated,
            )
            return jsonify(_build_account_payload(uid, claims)), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/profile", methods=["POST"])
    def account_profile():
        uid, claims, err = _resolve_auth_context()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        req_plan = payload.get("plan")
        if _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook():
            req_plan = None
        try:
            u_acc.update_profile(
                name=payload.get("name"),
                email=payload.get("email"),
                avatar_id=payload.get("avatar_id"),
                favorite_zone=payload.get("favorite_zone"),
                favorite_species=payload.get("favorite_species"),
                recolector_waitlist=payload.get("recolector_waitlist"),
                plan=req_plan,
            )
            return jsonify(_build_account_payload(uid, claims))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/custom-zones", methods=["GET"])
    def account_list_custom_zones():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        return jsonify({"custom_zones": u_acc.list_custom_zones()})

    @app.route("/api/account/custom-zones", methods=["POST"])
    def account_add_custom_zone():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        try:
            c_lon = float(payload.get("center_lon"))
            c_lat = float(payload.get("center_lat"))
        except (TypeError, ValueError):
            return jsonify({"error": "Coordenadas de centro inválidas."}), 400
        try:
            radius_km = float(payload.get("radius_km", 1.5))
        except (TypeError, ValueError):
            return jsonify({"error": "El parámetro 'radius_km' debe ser un número válido."}), 400
        if not math.isfinite(radius_km):
            return jsonify({"error": "El parámetro 'radius_km' debe ser un número válido."}), 400
        base_zone_id = payload.get("base_zone_id")
        if not base_zone_id or base_zone_id not in VALID_ZONES:
            if isinstance(eng, MultiZoneEngine):
                try:
                    insp = eng.inspect_point(c_lon, c_lat)
                    base_zone_id = insp.get("zone_id") or insp.get("nearest_zone_id") or VALID_ZONES[0]
                except Exception:
                    base_zone_id = VALID_ZONES[0]
            else:
                base_zone_id = VALID_ZONES[0]
        try:
            created = u_acc.add_custom_zone(
                name=payload.get("name", ""),
                center_lon=c_lon,
                center_lat=c_lat,
                radius_km=radius_km,
                base_zone_id=base_zone_id,
                set_favorite=bool(payload.get("set_favorite", False)),
                shape=payload.get("shape"),
                polygon=payload.get("polygon"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({**u_acc.build_payload(store.list_findings(user_id=uid)), "custom_zone": created}), 201

    @app.route("/api/account/custom-zones/<zone_id>", methods=["DELETE"])
    def account_delete_custom_zone(zone_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        if not u_acc.delete_custom_zone(zone_id):
            return jsonify({"error": "Zona favorita no encontrada."}), 404
        return jsonify(u_acc.build_payload(store.list_findings(user_id=uid)))

    @app.route("/api/account/permits", methods=["POST"])
    def account_add_permit():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        doc_bytes: Optional[bytes] = None
        doc_filename = ""
        doc_mime = ""
        if request.files or (request.content_type and "multipart/form-data" in request.content_type.lower()):
            payload = request.form
            up = request.files.get("document") or request.files.get("file") or next(iter(request.files.values()), None)
            if up is not None and up.filename:
                doc_filename = up.filename
                doc_mime = up.mimetype or ""
                doc_bytes = up.read()
        else:
            payload = request.get_json(silent=True) or {}
        try:
            created = u_acc.add_permit(
                coto_name=payload.get("coto_name", ""),
                municipality=payload.get("municipality", ""),
                holder_name=payload.get("holder_name", ""),
                code=payload.get("code", ""),
                valid_from=payload.get("valid_from", ""),
                valid_to=payload.get("valid_to", ""),
                daily_quota_kg=payload.get("daily_quota_kg", 5.0),
                notes=payload.get("notes", ""),
                document_bytes=doc_bytes,
                document_filename=doc_filename,
                document_mime=doc_mime,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({**u_acc.build_payload(store.list_findings(user_id=uid)), "permit": created}), 201

    @app.route("/api/account/permits/<permit_id>/document", methods=["POST"])
    def account_upload_permit_document(permit_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        up = request.files.get("document") or request.files.get("file") or next(iter(request.files.values()), None)
        if up is None:
            return jsonify({"error": "Adjunta un archivo PDF o imagen."}), 400
        try:
            updated = u_acc.attach_permit_document(
                permit_id=permit_id,
                document_bytes=up.read(),
                document_filename=up.filename or "",
                document_mime=up.mimetype or "",
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if updated is None:
            return jsonify({"error": "Permiso no encontrado."}), 404
        return jsonify({**u_acc.build_payload(store.list_findings(user_id=uid)), "permit": updated})

    @app.route("/api/account/permits/<permit_id>/document", methods=["GET"])
    def account_get_permit_document(permit_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        found = u_acc.get_permit_document(permit_id)
        if found is None:
            return jsonify({"error": "Documento no encontrado."}), 404
        meta, doc_bytes = found
        mime = str(meta.get("document_mime") or "application/pdf")
        ext = str(meta.get("document_ext") or ".pdf")
        safe_name = f"licencia_{permit_id}{ext}"
        return Response(
            doc_bytes,
            mimetype=mime,
            headers={
                "Content-Disposition": f'inline; filename="{safe_name}"',
                "Cache-Control": "private, max-age=3600",
            },
        )

    @app.route("/api/account/permits/<permit_id>", methods=["DELETE"])
    def account_delete_permit(permit_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        if not u_acc.delete_permit(permit_id):
            return jsonify({"error": "Permiso no encontrado."}), 404
        return jsonify(u_acc.build_payload(store.list_findings(user_id=uid)))

    @app.route("/api/account/reports", methods=["GET"])
    def account_reports():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        return jsonify({"reports": u_acc.build_payload(store.list_findings(user_id=uid))["reports"]})

    @app.route("/api/account/reports/<report_id>/pdf", methods=["GET"])
    def account_report_pdf(report_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        found = u_acc.get_report_pdf(report_id)
        if found is None:
            return jsonify({"error": "Informe no encontrado."}), 404
        meta, pdf_bytes = found
        filename = str(meta.get("filename") or f"{report_id}.pdf").replace('"', "")
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    @app.route("/api/account/reports/<report_id>", methods=["DELETE"])
    def account_delete_report(report_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        if not u_acc.delete_report(report_id):
            return jsonify({"error": "Informe no encontrado."}), 404
        return jsonify(u_acc.build_payload(store.list_findings(user_id=uid)))

    @app.route("/api/account/images", methods=["GET"])
    def account_images():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        return jsonify({"vision_images": u_acc.build_payload(store.list_findings(user_id=uid))["vision_images"]})

    @app.route("/api/account/images/<image_id>/file", methods=["GET"])
    def account_image_file(image_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        found = u_acc.get_vision_image_file(image_id)
        if found is None:
            return jsonify({"error": "Imagen no encontrada."}), 404
        meta, img_bytes = found
        mime = str(meta.get("mime") or "image/jpeg")
        return Response(
            img_bytes,
            mimetype=mime,
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @app.route("/api/account/images/<image_id>", methods=["DELETE"])
    def account_delete_image(image_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        if not u_acc.delete_vision_image(image_id):
            return jsonify({"error": "Imagen no encontrada."}), 404
        return jsonify(u_acc.build_payload(store.list_findings(user_id=uid)))

    @app.route("/api/account/harvests", methods=["POST"])
    def account_add_harvest():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        h_species = str(payload.get("species") or "edulis").strip()
        h_notes = str(payload.get("notes") or "")
        h_zone = payload.get("zone")
        loc_label = str(payload.get("location_label") or "").strip()

        raw_lon = payload.get("lon")
        raw_lat = payload.get("lat")
        lon_f: Optional[float] = None
        lat_f: Optional[float] = None
        try:
            h_date = _outing_day(payload.get("date"))
            sync_pin = _yes_or_no(payload, "sync_pin", True)
            if raw_lon not in (None, "") and raw_lat not in (None, ""):
                lon_f, lat_f = _coords(raw_lon, raw_lat)
            created = u_acc.add_harvest(
                harvest_date=h_date,
                species=h_species,
                kg=payload.get("kg", 0),
                zone=h_zone,
                notes=h_notes,
                lon=lon_f,
                lat=lat_f,
                location_label=loc_label,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        if sync_pin and lon_f is not None and lat_f is not None:
            finding_rec = store.add_finding(
                species=created["species"],
                lon=lon_f,
                lat=lat_f,
                target_date=created["date"],
                found=True,
                notes=created.get("notes", ""),
                kg=created["kg"],
                user_id=uid,
            )
            _invalidate_user_findings(uid)
            u_acc.link_harvest(created["id"], finding_rec["id"])
            created["finding_id"] = finding_rec["id"]

        return jsonify({**u_acc.build_payload(store.list_findings(user_id=uid)), "harvest": created}), 201

    @app.route("/api/account/harvests/<harvest_id>", methods=["DELETE"])
    def account_delete_harvest(harvest_id: str):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        # The spot that the diary created goes with it. One saved on the map stays: it was there on its own
        pin = next((h.get("finding_id") for h in u_acc.get_user().get("harvests") or []
                    if str(h.get("id")) == harvest_id and h.get("made_pin")), None)
        if pin is not None:
            store.delete_finding(pin, user_id=uid)
            _invalidate_user_findings(uid)
        if not u_acc.delete_harvest(harvest_id):
            return jsonify({"error": "Registro de colecta no encontrado."}), 404
        return jsonify({**u_acc.build_payload(store.list_findings(user_id=uid)), "deleted_finding_id": pin})

    @app.route("/api/account/calendar", methods=["GET"])
    def account_calendar():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        user = u_acc.get_user()
        today = date.today()
        req_zone = request.args.get("zone") or user.get("favorite_zone") or VALID_ZONES[0]
        base_zone, custom_zone, custom_circle = _resolve_custom_zone_param(req_zone, user_acc=u_acc)
        zone = base_zone or req_zone
        species = request.args.get("species") or user.get("favorite_species") or VALID_SPECIES[0]
        live = request.args.get("live", "false").lower() == "true"
        try:
            year = int(request.args.get("year") or today.year)
            month = int(request.args.get("month") or today.month)
        except ValueError:
            return jsonify({"error": "Parámetros 'year' y 'month' deben ser enteros."}), 400
        if not 1 <= month <= 12:
            return jsonify({"error": "El mes debe estar entre 1 y 12."}), 400
        if not 1900 <= year <= 2200:
            return jsonify({"error": "Año fuera de rango."}), 400
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400
        multi = isinstance(eng, MultiZoneEngine)
        if multi and zone not in eng.engines:
            return jsonify({"error": f"Unknown zone '{zone}'."}), 400
        if not multi and zone not in VALID_ZONES:
            return jsonify({"error": f"Unknown zone '{zone}'."}), 400

        today_iso = today.isoformat()
        n_days = _calendar.monthrange(year, month)[1]
        month_start = date(year, month, 1)
        month_end = date(year, month, n_days)
        is_free_plan = _is_free_calendar_plan(user.get("plan"))
        fc_end = today if is_free_plan else (today + timedelta(days=10))
        zone_eng = eng.engines[zone] if multi else eng
        # Monthly mask for multi-year band summary; individual days evaluate legal_grid(day_iso) != 0
        # so autumn-only areas match sync_weather_store.py on Sept/Dec boundary days.
        legal_mask = (zone_eng.legal_grid(month_start.isoformat(), weekly=False) != 0) & (zone_eng.legal_grid(month_end.isoformat(), weekly=False) != 0)
        try:
            circle_mask = zone_eng._area_mask(custom_circle)
        except OutOfCoverage as exc:
            return _bad_request(exc)
        if circle_mask is not None:
            legal_mask = legal_mask & circle_mask

        from boletus_madrid.weather import store as weather_store_mod
        _get_cal_mv = getattr(weather_store_mod, "current_calendar_model_version", None)
        cal_model_version = str(_get_cal_mv()) if callable(_get_cal_mv) else "v3"
        is_custom_zone = (custom_zone is not None) or str(req_zone).startswith(("cz-", "custom_"))

        fc: Dict[str, Any] = {}
        fc_days: Dict[str, Dict[str, Any]] = {}
        live_fc_active = False
        try:
            if not is_free_plan and not (month_end < today or month_start > fc_end):
                kw: Dict[str, Any] = {"zone_id": zone} if multi else {}
                if custom_circle is not None:
                    kw["custom_circle"] = custom_circle
                fc = eng.forecast_evolution(
                    species=species,
                    base_date=today_iso,
                    days=10,
                    scenario="autumn_bloom",
                    use_live_weather=live,
                    **kw,
                )
                fc_days = {d["date"]: d for d in fc.get("days", [])}
                live_fc_active = bool(live and fc_days and is_forecast_source(fc.get("weather_source")))
                if live and not live_fc_active:
                    fc_days = {}  # no weather service answered: these days are shown as what they are, the usual weather
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        def _best_legal_spot(eval_res: Dict[str, Any], day_iso: str) -> Tuple[float, float, float, float]:
            return zone_eng.best_legal_spot(eval_res, day_iso, custom_circle)

        # Index user's harvests & positive Studio findings by date for overlay & monthly totals
        all_harvests = list(user.get("harvests") or [])
        harvests_by_date: Dict[str, List[Dict[str, Any]]] = {}
        for h in all_harvests:
            h_date = str(h.get("date") or "")[:10]
            if h_date:
                harvests_by_date.setdefault(h_date, []).append(h)

        pos_findings_by_date: Dict[str, List[Dict[str, Any]]] = {}
        for f_item in store.list_findings(user_id=uid):
            if f_item.get("found") and not f_item.get("spot"):
                f_date = str(f_item.get("date") or "")[:10]
                if f_date:
                    pos_findings_by_date.setdefault(f_date, []).append(f_item)

        # Compute genuine multi-year historical baselines & inter-annual confidence bands (2y / 5y / 10y)
        hist_multi = zone_eng.compute_historical_multi_year_bands(
            species=species,
            year=year,
            month=month,
            legal_mask=legal_mask,
            windows=(2, 5, 10),
        )
        hist_by_date = hist_multi["by_date"] if hist_multi else {}
        historical_windows_meta = (
            hist_multi["meta"]
            if hist_multi
            else {
                "available_windows": [2, 5, 10],
                "default_window": 10,
                "year_ranges": {"2y": "2 años", "5y": "5 años", "10y": "10 años"},
                "n_years_total": 0,
            }
        )

        # Trailing days from previous month so the evolution chart still shows -3d..-10d
        # when today falls near the start of the month (e.g. Jan 1 shows Dec 22..31).
        leading_dates: List[date] = []
        if month_start <= today <= month_end:
            max_lead_prev = 3 if is_free_plan else 10
            days_in_cur_month_before_today = (today - month_start).days
            if days_in_cur_month_before_today < max_lead_prev:
                need_prev = max_lead_prev - days_in_cur_month_before_today
                leading_dates = [month_start - timedelta(days=k) for k in range(need_prev, 0, -1)]

        # Pre-fetch stored past weather ONCE for leading days + whole month (1 DB/Supabase call)
        past_covered_dates: set = set()
        if live and (month_start < today or leading_dates):
            past_end_dt = min(month_end, today - timedelta(days=1))
            if leading_dates:
                past_start_dt = leading_dates[0]
            else:
                past_start_dt = max(month_start, today - timedelta(days=3)) if is_free_plan else month_start
            if past_start_dt <= past_end_dt:
                try:
                    bulk_rows = zone_eng._weather_store.load_rows(
                        zone,
                        (past_start_dt - timedelta(days=28)).isoformat(),
                        past_end_dt.isoformat(),
                    )
                    if bulk_rows:
                        avail_set = set(bulk_rows.keys())
                        n_span = (past_end_dt - past_start_dt).days + 1
                        for off_p in range(n_span):
                            dp = past_start_dt + timedelta(days=off_p)
                            if all((dp - timedelta(days=k)).isoformat() in avail_set for k in range(29)):
                                past_covered_dates.add(dp.isoformat())
                except Exception:
                    past_covered_dates = set()

        chart_leading_days: List[Dict[str, Any]] = []
        if leading_dates:
            prev_y, prev_m = leading_dates[0].year, leading_dates[0].month
            prev_hist_multi = zone_eng.compute_historical_multi_year_bands(
                species=species,
                year=prev_y,
                month=prev_m,
                legal_mask=legal_mask,
                windows=(2, 5, 10),
            )
            prev_hist_by_date = prev_hist_multi["by_date"] if prev_hist_multi else {}
            for ld in leading_dates:
                l_iso = ld.isoformat()
                l_past_ago = (today - ld).days
                l_hist_windows = {}
                l_bands = prev_hist_by_date.get(l_iso) or {}
                l_hist_pct, lh_lon, lh_lat, lh_elev = 0.0, 0.0, 0.0, 0.0
                if l_bands:
                    l_win_ints = tuple(int(w[:-1]) for w in l_bands.keys())
                    l_spots = (
                        zone_eng.usual_best_spots(species, l_iso, l_win_ints, custom_circle)
                        if hasattr(zone_eng, "usual_best_spots")
                        else {w_i: zone_eng.usual_best_spot(species, l_iso, w_i, custom_circle) for w_i in l_win_ints}
                    )
                    for w_key, band in l_bands.items():
                        w_pct, w_lon, w_lat, w_elev = l_spots[int(w_key[:-1])]
                        l_hist_windows[w_key] = {
                            **band,
                            "pct": w_pct,
                            "low": round(max(0.0, w_pct - band["spread"]), 1),
                            "high": round(min(100.0, w_pct + band["spread"]), 1),
                        }
                        if w_key == "10y":
                            l_hist_pct, lh_lon, lh_lat, lh_elev = w_pct, w_lon, w_lat, w_elev
                if "10y" not in l_hist_windows:
                    ev_lh = zone_eng.evaluate(species=species, target_date=l_iso, scenario="climatology", use_live_weather=False)
                    l_hist_pct, lh_lon, lh_lat, lh_elev = _best_legal_spot(ev_lh, l_iso)
                    if not l_hist_windows:
                        fb_sp = round(max(4.0, min(14.0, l_hist_pct * 0.25 + 3.0)), 1)
                        l_hist_windows = {
                            f"{w}y": {
                                "pct": l_hist_pct,
                                "low": round(max(0.0, l_hist_pct - fb_sp), 1),
                                "high": round(min(100.0, l_hist_pct + fb_sp), 1),
                                "spread": fb_sp,
                                "years": w,
                            }
                            for w in (2, 5, 10)
                        }
                l_motor_pct: Optional[float] = None
                if live and l_iso in past_covered_dates:
                    ev_l = zone_eng.evaluate(species=species, target_date=l_iso, scenario="autumn_bloom", use_live_weather=True)
                    w_l = zone_eng._get_weather_for_date(l_iso, scenario="autumn_bloom", use_live_weather=True)
                    l_precip = float(w_l.precip_mm[-1])
                    l_pct, l_lon, l_lat, l_elev = _best_legal_spot(ev_l, l_iso)
                    l_motor_pct = l_pct
                    l_scen = "live"
                    l_is_hist = False
                    if is_free_plan:
                        l_scen = "climatology"
                        l_is_hist = True
                        l_pct, l_lon, l_lat, l_elev = l_hist_pct, lh_lon, lh_lat, lh_elev
                else:
                    w_l = zone_eng._get_weather_for_date(l_iso, scenario="climatology", use_live_weather=False)
                    l_precip = float(w_l.precip_mm[-1])
                    l_scen = "climatology"
                    l_is_hist = True
                    l_pct, l_lon, l_lat, l_elev = l_hist_pct, lh_lon, lh_lat, lh_elev
                l_harvs = harvests_by_date.get(l_iso, [])
                l_pins = pos_findings_by_date.get(l_iso, [])
                l_studio_url = (
                    f"/studio?zone={req_zone}&species={species}&date={l_iso}"
                    f"&lon={l_lon:.5f}&lat={l_lat:.5f}&scenario={l_scen}&inspect=1"
                )
                if l_scen == "climatology":
                    l_studio_url += "&live=0"
                chart_leading_days.append({
                    "date": l_iso,
                    "day": ld.day,
                    "weekday": WEEKDAYS_ES[ld.weekday()],
                    "day_offset": -l_past_ago,
                    "suitability_pct": l_pct,
                    "historical_pct": l_hist_pct,
                    "historical_by_window": l_hist_windows,
                    "motor_pct": l_motor_pct,
                    "rating": _calendar_rating(l_pct),
                    "precip_mm": round(l_precip, 1),
                    "scenario": l_scen,
                    "is_forecast": False,
                    "is_historical": l_is_hist,
                    "is_today": False,
                    "is_leading": True,
                    "off_season": is_off_season(ld.timetuple().tm_yday, eng.profiles[species]),
                    "confidence_level": None,
                    "confidence_label": None,
                    "uncertainty_pct": None,
                    "band_low_pct": None,
                    "band_high_pct": None,
                    "target_lon": l_lon,
                    "target_lat": l_lat,
                    "target_elev_m": l_elev,
                    "studio_url": l_studio_url,
                    "harvests": l_harvs,
                    "harvests_kg": round(sum(float(h.get("kg", 0.0)) for h in l_harvs), 2),
                    "has_find": bool(l_harvs or l_pins),
                })

        days: List[Dict[str, Any]] = []
        total_month_kg = 0.0
        for dnum in range(1, n_days + 1):
            d = date(year, month, dnum)
            iso = d.isoformat()
            is_today_flag = d == today
            fcd = None if is_free_plan else fc_days.get(iso)

            # What is usual that day is the best score of its map, the one the link opens. From the year-by-year run
            # comes only how much the years differ from each other.
            hist_windows_day = {}
            day_bands = hist_by_date.get(iso) or {}
            if day_bands:
                win_ints = tuple(int(w[:-1]) for w in day_bands.keys())
                spots_by_win = (
                    zone_eng.usual_best_spots(species, iso, win_ints, custom_circle)
                    if hasattr(zone_eng, "usual_best_spots")
                    else {w_i: zone_eng.usual_best_spot(species, iso, w_i, custom_circle) for w_i in win_ints}
                )
                for window, band in day_bands.items():
                    w_pct, w_lon, w_lat, w_elev = spots_by_win[int(window[:-1])]
                    hist_windows_day[window] = {
                        **band,
                        "pct": w_pct,
                        "low": round(max(0.0, w_pct - band["spread"]), 1),
                        "high": round(min(100.0, w_pct + band["spread"]), 1),
                    }
                    if window == "10y":
                        hist_pct, h_lon, h_lat, h_elev = w_pct, w_lon, w_lat, w_elev
            if "10y" not in hist_windows_day:
                ev_hist = zone_eng.evaluate(
                    species=species,
                    target_date=iso,
                    scenario="climatology",
                    use_live_weather=False,
                )
                hist_pct, h_lon, h_lat, h_elev = _best_legal_spot(ev_hist, iso)
                if not hist_windows_day:
                    # Graceful fallback if 10y archive is unavailable offline
                    fallback_sp = round(max(4.0, min(14.0, hist_pct * 0.25 + 3.0)), 1)
                    hist_windows_day = {
                        f"{w}y": {
                            "pct": hist_pct,
                            "low": round(max(0.0, hist_pct - fallback_sp), 1),
                            "high": round(min(100.0, hist_pct + fallback_sp), 1),
                            "spread": fallback_sp,
                            "years": w,
                        }
                        for w in (2, 5, 10)
                    }

            # Determine whether real observed weather is available for recent past days (d < today)
            # directly from WeatherHistoryStore (0 extra network calls):
            # - Free plan: up to 3 previous days (-3d..-1d) + Today (+0d) so the chart contrasts
            #   Motor Boletaria vs. historical climatology right up to today without leaking future days.
            # - Pro/Pro+/Guía: all past days in the month covered by SQLite + full +0..+10d forecast.
            past_days_ago = (today - d).days
            can_use_past_motor = bool(live and past_days_ago >= 1 and iso in past_covered_dates)

            motor_pct: Optional[float] = None
            free_today = None
            if is_free_plan and is_today_flag and live:
                free_today = zone_eng._get_weather_for_date(
                    iso,
                    scenario="autumn_bloom",
                    use_live_weather=True,
                    base_date=today_iso,
                )
            if free_today is not None and is_forecast_source(free_today.source):
                ev = zone_eng.evaluate(
                    species=species,
                    target_date=iso,
                    scenario="autumn_bloom",
                    use_live_weather=True,
                    base_date=today_iso,
                )
                live_fc_active = True
                w_day = free_today
                day_scenario = "live"
                precip = float(w_day.precip_mm[-1])
                is_fc = False
                is_hist = False
                day_offset: Optional[int] = 0
                pct, t_lon, t_lat, t_elev = _best_legal_spot(ev, iso)
                motor_pct = pct
            elif fcd is not None:
                ev = zone_eng.evaluate(
                    species=species,
                    target_date=iso,
                    scenario="autumn_bloom",
                    use_live_weather=live,
                    base_date=today_iso,
                )
                day_scenario = "live" if live else "autumn_bloom"
                precip = float(fcd.get("precip_mm", 0.0))
                is_fc = True
                is_hist = False
                day_offset = (d - today).days
                pct, t_lon, t_lat, t_elev = _best_legal_spot(ev, iso)
                motor_pct = pct if live else None
            elif can_use_past_motor:
                ev = zone_eng.evaluate(
                    species=species,
                    target_date=iso,
                    scenario="autumn_bloom",
                    use_live_weather=True,
                )
                w_day = zone_eng._get_weather_for_date(
                    iso,
                    scenario="autumn_bloom",
                    use_live_weather=True,
                )
                day_scenario = "live"
                precip = float(w_day.precip_mm[-1])
                is_fc = False
                is_hist = False
                day_offset = -past_days_ago
                pct, t_lon, t_lat, t_elev = _best_legal_spot(ev, iso)
                motor_pct = pct
                # Keep Free plan calendar cells gated to climatology for non-today dates while
                # exposing motor_pct strictly for the 3-day past comparison in the chart.
                if is_free_plan:
                    day_scenario = "climatology"
                    is_hist = True
                    pct, t_lon, t_lat, t_elev = hist_pct, h_lon, h_lat, h_elev
            else:
                w_day = zone_eng._get_weather_for_date(
                    iso,
                    scenario="climatology",
                    use_live_weather=False,
                )
                day_scenario = "climatology"
                precip = float(w_day.precip_mm[-1])
                is_fc = False
                is_hist = True if (is_free_plan and not is_today_flag) else bool(d > fc_end)
                day_offset = 0 if is_today_flag else None
                pct, t_lon, t_lat, t_elev = hist_pct, h_lon, h_lat, h_elev

            conf_level: Optional[str] = None
            conf_label: Optional[str] = None
            unc_pct: Optional[float] = None
            band_lo: Optional[float] = None
            band_hi: Optional[float] = None
            if not is_free_plan and is_fc and live_fc_active and day_offset is not None:
                if day_offset == 0:
                    conf_level, conf_label = "alta", "Alta"
                    unc_pct = 0.0
                    band_lo, band_hi = pct, pct
                else:  # the same margin as the curve of the Studio, which is where these days come from
                    unc_pct = fcd.get("uncertainty_pct")
                    conf_level, conf_label = fcd.get("confidence_level"), fcd.get("confidence_label")
                    band_lo, band_hi = fcd.get("band_low_pct"), fcd.get("band_high_pct")
            elif is_free_plan and is_today_flag and live_fc_active:
                conf_level, conf_label = "alta", "Alta"
                unc_pct = 0.0
                band_lo, band_hi = pct, pct

            day_harvests = harvests_by_date.get(iso, [])
            day_pos_pins = pos_findings_by_date.get(iso, [])
            day_kg = round(sum(float(h.get("kg", 0.0)) for h in day_harvests), 2)
            total_month_kg += day_kg

            studio_url = (
                f"/studio?zone={req_zone}&species={species}&date={iso}"
                f"&lon={t_lon:.5f}&lat={t_lat:.5f}&scenario={day_scenario}&inspect=1"
            )
            if day_scenario == "climatology":
                studio_url += "&live=0"
            closed = zone_eng.closed_day(iso)
            days.append({
                "date": iso,
                "closed": closed is not None,
                "closed_text": closed["text"] if closed else "",
                "day": dnum,
                "weekday": WEEKDAYS_ES[d.weekday()],
                "day_offset": day_offset,
                "suitability_pct": pct,
                "historical_pct": hist_pct,
                "historical_by_window": hist_windows_day,
                "motor_pct": motor_pct,
                "rating": _calendar_rating(pct),
                "precip_mm": round(precip, 1),
                "scenario": day_scenario,
                "is_forecast": is_fc,
                "is_historical": is_hist,
                "is_today": is_today_flag,
                "off_season": is_off_season(d.timetuple().tm_yday, eng.profiles[species]),
                "confidence_level": conf_level,
                "confidence_label": conf_label,
                "uncertainty_pct": unc_pct,
                "band_low_pct": band_lo,
                "band_high_pct": band_hi,
                "target_lon": t_lon,
                "target_lat": t_lat,
                "target_elev_m": t_elev,
                "studio_url": studio_url,
                "harvests": day_harvests,
                "harvests_kg": day_kg,
                "has_find": bool(day_harvests or day_pos_pins),
            })

        # Month-scoped forecast confidence summary (strictly over visible +1..+10d days)
        forecast_confidence_summary: Dict[str, Any] = {"has_confidence": False}
        vis_fc_conf = [
            d_item for d_item in days
            if d_item["is_forecast"]
            and d_item["day_offset"] is not None
            and d_item["day_offset"] >= 1
            and d_item["uncertainty_pct"] is not None
            and d_item["confidence_level"] is not None
        ]
        if not is_free_plan and vis_fc_conf:
            sps = [float(d_item["uncertainty_pct"]) for d_item in vis_fc_conf]
            lvls = [str(d_item["confidence_level"]) for d_item in vis_fc_conf]
            avg_sp = float(np.mean(sps))
            n_baja = sum(1 for lv in lvls if lv == "baja")
            n_alta = sum(1 for lv in lvls if lv == "alta")
            if n_baja >= 2 or avg_sp >= 10.5:
                ov_lvl, ov_lbl = "baja", "Baja"
            elif n_alta >= max(1, len(lvls) - 1) and avg_sp <= 4.5:
                ov_lvl, ov_lbl = "alta", "Alta"
            else:
                ov_lvl, ov_lbl = "media", "Media"
            forecast_confidence_summary = {
                "has_confidence": True,
                "level": ov_lvl,
                "label": ov_lbl,
                "avg_uncertainty_pct": round(avg_sp, 1),
                "window_days_in_month": len(vis_fc_conf),
            }

        # Persist today's live +0..+10d calendar predictions & assemble day-by-day drift history
        # (including saved -10d..0d trajectories for past days in the month)
        forecast_drift: Dict[str, Any] = {
            "available": False,
            "gated_plan": is_free_plan,
            "has_history": False,
            "issued_today": today_iso,
            "model_version": cal_model_version,
            "targets": [],
        }
        if not is_free_plan:
            vis_live_fc = (
                [
                    d_item for d_item in days
                    if d_item["is_forecast"] and d_item["day_offset"] is not None and 0 <= d_item["day_offset"] <= 10
                ]
                if live_fc_active
                else []
            )
            vis_past_days = list(chart_leading_days) + [d_item for d_item in days if d_item["date"] < today_iso]
            if vis_live_fc or vis_past_days:
                _weather_fresh_today = False
                if vis_live_fc:
                    try:
                        _weather_fresh_today = zone_eng._weather_store.has_forecast_snapshot_today(
                            zone, today_iso
                        )
                    except Exception:
                        _weather_fresh_today = False
                hist_map: Dict[str, List[Dict[str, Any]]] = {}
                try:
                    if vis_live_fc and _weather_fresh_today and not is_custom_zone:
                        upsert_rows = [
                            {
                                "target_date": d_item["date"],
                                "suitability_pct": d_item["suitability_pct"],
                                "uncertainty_pct": d_item["uncertainty_pct"],
                                "confidence_level": d_item["confidence_level"],
                            }
                            for d_item in vis_live_fc
                        ]
                        try:
                            zone_eng._weather_store.upsert_calendar_forecasts(
                                zone_id=req_zone,
                                species=species,
                                issued_date=today_iso,
                                rows=upsert_rows,
                                model_version=cal_model_version,
                            )
                        except TypeError:
                            zone_eng._weather_store.upsert_calendar_forecasts(
                                zone_id=req_zone,
                                species=species,
                                issued_date=today_iso,
                                rows=upsert_rows,
                            )
                    if not is_custom_zone:
                        if vis_live_fc:
                            try:
                                fc_hist = zone_eng._weather_store.load_calendar_forecast_history(
                                    zone_id=req_zone,
                                    species=species,
                                    target_dates=[d_item["date"] for d_item in vis_live_fc],
                                    as_of_date=today_iso,
                                    model_version=cal_model_version,
                                )
                            except TypeError:
                                fc_hist = zone_eng._weather_store.load_calendar_forecast_history(
                                    zone_id=req_zone,
                                    species=species,
                                    target_dates=[d_item["date"] for d_item in vis_live_fc],
                                    as_of_date=today_iso,
                                )
                            hist_map.update(fc_hist)
                        if vis_past_days:
                            past_dates_req = [d_item["date"] for d_item in vis_past_days]
                            if hasattr(zone_eng._weather_store, "load_past_calendar_forecast_history"):
                                past_hist = zone_eng._weather_store.load_past_calendar_forecast_history(
                                    zone_id=req_zone,
                                    species=species,
                                    target_dates=past_dates_req,
                                    as_of_date=today_iso,
                                    preferred_model_version=cal_model_version,
                                )
                            else:
                                try:
                                    past_hist = zone_eng._weather_store.load_calendar_forecast_history(
                                        zone_id=req_zone,
                                        species=species,
                                        target_dates=past_dates_req,
                                        as_of_date=today_iso,
                                        model_version=cal_model_version,
                                    )
                                except TypeError:
                                    past_hist = zone_eng._weather_store.load_calendar_forecast_history(
                                        zone_id=req_zone,
                                        species=species,
                                        target_dates=past_dates_req,
                                        as_of_date=today_iso,
                                    )
                            hist_map.update(past_hist)
                except Exception:
                    hist_map = {}

                yest_iso = (today - timedelta(days=1)).isoformat()
                drift_targets: List[Dict[str, Any]] = []
                drift_candidates = [
                    d_item for d_item in (list(chart_leading_days) + list(days))
                    if (d_item in vis_live_fc) or (d_item["date"] < today_iso and bool(hist_map.get(d_item["date"])))
                ]
                for d_item in drift_candidates:
                    iso = d_item["date"]
                    is_past_day = iso < today_iso
                    target_dt = date.fromisoformat(iso)
                    raw_pts = list(hist_map.get(iso) or [])
                    series_mv = str(raw_pts[0].get("model_version") or cal_model_version) if raw_pts else cal_model_version
                    if not is_past_day:
                        if _weather_fresh_today and not any(p["issued_date"] == today_iso for p in raw_pts):
                            raw_pts.append({
                                "issued_date": today_iso,
                                "suitability_pct": d_item["suitability_pct"],
                                "uncertainty_pct": d_item["uncertainty_pct"],
                                "confidence_level": d_item["confidence_level"],
                                "model_version": cal_model_version,
                            })
                    elif (
                        series_mv == cal_model_version
                        and d_item.get("motor_pct") is not None
                        and not any(str(p.get("issued_date") or "")[:10] == iso for p in raw_pts)
                    ):
                        raw_pts.append({
                            "issued_date": iso,
                            "suitability_pct": d_item["motor_pct"],
                            "uncertainty_pct": 0.0,
                            "confidence_level": "alta",
                            "model_version": cal_model_version,
                        })
                    pts: List[Dict[str, Any]] = []
                    for p in raw_pts:
                        p_iso = str(p["issued_date"])[:10]
                        try:
                            p_dt = date.fromisoformat(p_iso)
                            days_before = max(0, (today - p_dt).days)
                            lead_days = max(0, (target_dt - p_dt).days)
                        except ValueError:
                            days_before = 0
                            lead_days = 0
                        pts.append({
                            "issued_date": p_iso,
                            "days_before_today": days_before,
                            "lead_days": lead_days,
                            "is_observed_anchor": p_iso == iso,
                            "suitability_pct": round(float(p["suitability_pct"]), 1),
                            "uncertainty_pct": round(float(p["uncertainty_pct"]), 1)
                            if p.get("uncertainty_pct") is not None
                            else None,
                            "confidence_level": p.get("confidence_level"),
                        })
                    pts.sort(key=lambda x: x["issued_date"])
                    cur_pct = float(pts[-1]["suitability_pct"]) if (is_past_day and pts) else float(d_item["suitability_pct"])
                    prior_pts = [p for p in pts if p["issued_date"] < (iso if is_past_day else today_iso)]
                    delta_oldest: Optional[float] = None
                    oldest_days_ago = 0
                    if prior_pts:
                        delta_oldest = round(cur_pct - float(prior_pts[0]["suitability_pct"]), 1)
                        oldest_days_ago = int(prior_pts[0]["lead_days"] if is_past_day else prior_pts[0]["days_before_today"])
                    yest_ref_iso = (target_dt - timedelta(days=1)).isoformat() if is_past_day else yest_iso
                    yest_pt = next((p for p in prior_pts if p["issued_date"] == yest_ref_iso), None)
                    delta_yest = (
                        round(cur_pct - float(yest_pt["suitability_pct"]), 1)
                        if yest_pt is not None
                        else None
                    )
                    if len(pts) >= 2:
                        delta_pct: Optional[float] = round(
                            float(pts[-1]["suitability_pct"]) - float(pts[0]["suitability_pct"]), 1
                        )
                        try:
                            delta_span_days = max(
                                0,
                                (date.fromisoformat(pts[-1]["issued_date"]) - date.fromisoformat(pts[0]["issued_date"])).days,
                            )
                        except ValueError:
                            delta_span_days = 0
                        if delta_pct >= 3.0:
                            trend = "subiendo"
                        elif delta_pct <= -3.0:
                            trend = "bajando"
                        else:
                            trend = "estable"
                    else:
                        delta_pct = None
                        delta_span_days = 0
                        trend = "sin_historial"
                    drift_targets.append({
                        "target_date": iso,
                        "day": d_item["day"],
                        "weekday": d_item["weekday"],
                        "day_offset": d_item["day_offset"],
                        "is_past": is_past_day,
                        "off_season": bool(d_item["off_season"]),
                        "model_version": series_mv,
                        "is_prior_model_version": bool(is_past_day and series_mv != cal_model_version),
                        "current_pct": cur_pct,
                        "uncertainty_pct": d_item["uncertainty_pct"],
                        "band_low_pct": d_item["band_low_pct"],
                        "band_high_pct": d_item["band_high_pct"],
                        "confidence_level": d_item["confidence_level"],
                        "confidence_label": d_item["confidence_label"],
                        "points": pts,
                        "delta_pct": delta_pct,
                        "delta_span_days": delta_span_days,
                        "trend": trend,
                        "delta_from_oldest_pct": delta_oldest,
                        "oldest_days_ago": oldest_days_ago,
                        "delta_from_yesterday_pct": delta_yest,
                    })
                forecast_drift = {
                    "available": bool(drift_targets),
                    "gated_plan": False,
                    "has_history": any(len(t["points"]) >= 2 for t in drift_targets),
                    "issued_today": today_iso,
                    "model_version": cal_model_version,
                    "targets": drift_targets,
                }

        total_season_kg = round(sum(float(h.get("kg", 0.0)) for h in all_harvests), 2)
        window_in_month = month_start <= fc_end and month_end >= today
        forecast_unavailable = live and window_in_month and not live_fc_active
        if is_free_plan:
            live_candidates = [d for d in days if d.get("is_today") and not forecast_unavailable]
        else:
            live_candidates = [d for d in days if d.get("is_forecast")]
        future_candidates = [d for d in days if d["date"] >= today_iso]

        if live_candidates:
            rank_pool = live_candidates
            rank_scope = "live_window"
        elif future_candidates:
            rank_pool = future_candidates
            rank_scope = "future_month"
        else:
            rank_pool = []
            rank_scope = "past_month"

        rank_pool = [x for x in rank_pool if not x["closed"]]  # never recommend a day when it is forbidden
        ranked = sorted(rank_pool, key=lambda x: (-x["suitability_pct"], x["date"]))
        best_days = [x["date"] for x in ranked[:3] if x["rating"] != "bajo"]
        best_days.sort()
        zone_name = (
            f"{custom_zone['name']} (radio {custom_zone['radius_km']} km)"
            if custom_zone
            else (fc.get("zone_name") or getattr(zone_eng.cfg, "name", zone))
        )
        if not custom_zone and multi and zone in getattr(eng, "zones_cfg", {}):
            zone_name = eng.zones_cfg[zone].name
        species_name = fc.get("species_name") or eng.profiles[species]["scientific_name"]
        month_name = MONTH_NAMES_ES[month]
        if best_days:
            best = next(x for x in ranked if x["rating"] != "bajo")
            if best["is_today"] and is_free_plan:
                basis_note = "según la observación meteorológica de hoy"
            elif best["is_forecast"]:
                basis_note = "según la previsión meteorológica activa (+10 días)"
            elif best["is_historical"]:
                basis_note = (
                    "estimada con serie histórica climática 2016–2025"
                    if is_free_plan
                    else "estimada con serie histórica climática 2016–2025 (> +10 días; se afinará al entrar en la ventana de 10 días)"
                )
            else:
                basis_note = (
                    "según lo habitual en esas fechas: ahora mismo no hay previsión"
                    if forecast_unavailable
                    else "según referencia climática de temporada"
                )
            recommendation = (
                f"Mejor ventana en {month_name} de {year}: {best['weekday']} {best['day']} "
                f"({best['suitability_pct']:.0f}% de idoneidad máxima recolectable para {species_name} en {zone_name}, {basis_note})."
            )
        elif is_free_plan and rank_scope == "live_window" and zone_eng.closed_day(today_iso):
            shut = zone_eng.closed_day(today_iso)
            recommendation = f"Hoy no se puede: {shut['rule'][0].lower()}{shut['rule'][1:]}. Puedes ir desde el {shut['next_open_text']}."
        elif rank_scope == "live_window":
            recommendation = (
                f"Sin días óptimos en los próximos 10 días para {species_name} en {zone_name}."
                if not is_free_plan
                else f"Hoy no muestra condiciones favorables para {species_name} en {zone_name}."
            )
        elif rank_scope == "past_month":
            recommendation = f"{month_name.capitalize()} de {year} corresponde a un mes pasado."
        else:
            has_hist_only = all(d["is_historical"] for d in days)
            hist_suffix = " (estimación de serie histórica climática 2016–2025 > +10 días)" if has_hist_only else ""
            recommendation = (
                f"{month_name.capitalize()} de {year} no muestra días claramente favorables para "
                f"{species_name} en {zone_name}{hist_suffix}; conviene esperar a lluvias y bajada térmica."
            )
        return jsonify({
            "zone_id": req_zone,
            "base_zone_id": zone,
            "custom_zone": custom_zone,
            "zone_name": zone_name,
            "species": species,
            "species_name": species_name,
            "metric_description": "Idoneidad máxima en zona recolectable de la comarca (Boletáculo®)",
            "year": year,
            "month": month,
            "month_name_es": month_name,
            "today": today_iso,
            "plan_tier": "free" if is_free_plan else "pro",
            "total_month_kg": round(total_month_kg, 2),
            "total_season_kg": total_season_kg,
            "days": days,
            "chart_leading_days": chart_leading_days,
            "best_days": best_days,
            "forecast_unavailable": forecast_unavailable,
            "recommendation": recommendation,
            "forecast_confidence_summary": forecast_confidence_summary,
            "forecast_drift": forecast_drift,
            "historical_windows_meta": historical_windows_meta,
        })

    @app.route("/api/account/logout", methods=["POST"])
    def account_logout():
        uid, claims, err = _resolve_auth_context()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        u_acc.logout()
        resp = make_response(jsonify(_build_account_payload(uid, claims)), 200)
        return _clear_auth_cookie(resp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "user_data": "supabase" if documents is not None else "local",
            "pilot": eng.cfg.name,
            "grid": {
                "crs": eng.grid.crs,
                "width": eng.grid.width,
                "height": eng.grid.height,
                "resolution_m": eng.grid.resolution_m,
            },
        })

    def _parse_zones_param() -> Optional[List[str]]:
        raw = request.args.get("zones")
        if not raw:
            return None
        parsed = [z.strip() for z in raw.split(",") if z.strip()]
        return parsed or None

    def _filter_geojson_by_zones(fc: dict, raw_zones: Optional[str], id_prop: str = "zone_id") -> dict:
        if not raw_zones:
            return fc
        allowed = {z.strip() for z in raw_zones.split(",") if z.strip()}
        if not allowed:
            return fc
        feats = [
            f for f in (fc.get("features") or [])
            if (f.get("properties") or {}).get(id_prop) in allowed
        ]
        return {"type": "FeatureCollection", "features": feats}

    @app.route("/api/zones", methods=["GET"])
    def zones():
        zone_ids = _parse_zones_param()
        if isinstance(eng, MultiZoneEngine):
            return jsonify(eng.get_zones_geojson(zone_ids=zone_ids))
        return jsonify(_filter_geojson_by_zones(eng.get_zones_geojson(), request.args.get("zones"), id_prop="id"))

    @app.route("/api/cotos", methods=["GET"])
    def cotos():
        zone_ids = _parse_zones_param()
        if isinstance(eng, MultiZoneEngine):
            return jsonify(eng.get_cotos_geojson(zone_ids=zone_ids))
        return jsonify(_filter_geojson_by_zones(eng.get_cotos_geojson(), request.args.get("zones"), id_prop="zone_id"))

    @app.route("/api/contours", methods=["GET"])
    def contours():
        try:
            step_m = normalize_contour_step_m(int(request.args.get("step", "100")))
        except ValueError:
            step_m = 100
        zone_ids = _parse_zones_param()
        if isinstance(eng, MultiZoneEngine):
            return jsonify(eng.get_contours_geojson(step_m=step_m, zone_ids=zone_ids))
        return jsonify(_filter_geojson_by_zones(eng.get_contours_geojson(step_m=step_m), request.args.get("zones"), id_prop="zone_id"))

    parkings_cache: Dict[str, Any] = {"mtime": -1.0, "rows": [], "attribution": ""}

    @app.route("/api/parkings", methods=["GET"])
    def parkings_geojson():
        path = PROJECT_ROOT / "config" / "parkings.json"
        rows: List[Dict[str, Any]] = []
        if path.exists():
            mtime = path.stat().st_mtime
            if mtime != parkings_cache["mtime"]:
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                    parkings_cache["rows"] = list(raw.get("parkings") or [])
                    parkings_cache["attribution"] = str(raw.get("attribution") or "")
                    parkings_cache["mtime"] = mtime
                except Exception:
                    parkings_cache["rows"] = []
            rows = parkings_cache["rows"]
        zone_ids = _parse_zones_param()
        allowed = set(zone_ids) if zone_ids else None
        features = []
        for p in rows:
            zid = p.get("zone_id")
            if allowed is not None and zid not in allowed:
                continue
            lon, lat = p.get("lon"), p.get("lat")
            if lon is None or lat is None:
                continue
            features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "name": p.get("name") or "Aparcamiento público",
                        "kind": p.get("kind") or "parking",
                        "zone_id": zid,
                        "capacity": p.get("capacity"),
                        "fee": p.get("fee") or "",
                    },
                    "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                }
            )
        resp = jsonify({"type": "FeatureCollection", "attribution": parkings_cache["attribution"], "features": features})
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.route("/api/weather_status", methods=["GET"])
    def weather_status():
        return jsonify(eng.get_weather_status())

    @app.route("/api/findings", methods=["GET"])
    def get_findings():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        species = request.args.get("species") or None
        return jsonify({
            "personal_version": _own_findings(uid)[0],
            "items": store.list_findings(species=species, user_id=uid),
            "geojson": store.to_geojson(species=species, user_id=uid),
        })

    @app.route("/api/findings", methods=["POST"])
    def create_finding():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        species = str(payload.get("species", "edulis"))
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400

        notes = str(payload.get("notes") or "").strip()
        try:
            lon, lat = _coords(payload.get("lon"), payload.get("lat"))
            found = _yes_or_no(payload, "found", True)
            target_date = _outing_day(payload.get("date"), spot=found and notes in SPOT_NOTES)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        raw_kg = payload.get("kg")
        kg_val: Optional[float] = None
        if raw_kg not in (None, ""):
            try:
                kg_val = float(raw_kg)
            except (TypeError, ValueError):
                return jsonify({"error": "El peso (kg) debe ser un número válido."}), 400
            if not math.isfinite(kg_val) or kg_val <= 0.0 or kg_val > 50.0:
                return jsonify({"error": "El peso (kg) debe estar entre 0,1 y 50,0 kg."}), 400

        rec = store.add_finding(
            species=species,
            lon=lon,
            lat=lat,
            target_date=target_date,
            found=found,
            notes=notes,
            kg=kg_val if found else None,
            user_id=uid,
        )
        _invalidate_user_findings(uid)

        if found and kg_val is not None:
            zone_val = payload.get("zone")
            if zone_val not in VALID_ZONES:
                zone_val = None
                if isinstance(eng, MultiZoneEngine):
                    try:
                        insp = eng.inspect_point(lon, lat, species=species, target_date=target_date)
                        if insp.get("in_bounds") and insp.get("zone_id") in VALID_ZONES:
                            zone_val = insp["zone_id"]
                    except Exception:
                        zone_val = None
                if not zone_val:
                    zone_val = u_acc.get_user().get("favorite_zone") or VALID_ZONES[0]
            try:
                harv = u_acc.add_harvest(
                    harvest_date=target_date,
                    species=species,
                    kg=kg_val,
                    zone=zone_val,
                    notes=notes,
                    lon=lon,
                    lat=lat,
                    finding_id=rec["id"],
                )
                rec["harvest_id"] = harv["id"]
            except ValueError:
                pass

        return jsonify(rec), 201

    @app.route("/api/findings/<int:finding_id>", methods=["PATCH", "PUT"])
    def update_finding(finding_id: int):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        payload = request.get_json(silent=True) or {}
        species = str(payload.get("species", "")).strip()
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400
        updated = store.update_finding(finding_id, species=species, user_id=uid)
        if not updated:
            return jsonify({"error": "Finding not found."}), 404
        _invalidate_user_findings(uid)
        return jsonify(updated)

    @app.route("/api/findings/<int:finding_id>", methods=["DELETE"])
    def remove_finding(finding_id: int):
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        _user_account_store(uid).unlink_finding(finding_id)  # first: if the next step fails, they can try again
        deleted = store.delete_finding(finding_id, user_id=uid)
        if not deleted:
            return jsonify({"error": "Finding not found."}), 404
        _invalidate_user_findings(uid)
        return jsonify({"deleted": True, "id": finding_id})

    @app.route("/api/improving_sectors", methods=["GET"])
    def improving_sectors():
        uid, _, err = _resolve_auth_context(allow_default_when_global_required=True)
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        species = request.args.get("species", "edulis")
        base_date = request.args.get("date") or date.today().isoformat()
        try:
            days = int(request.args.get("days", "10"))
            top_n = max(1, min(int(request.args.get("top_n", "5")), 10))
        except ValueError:
            return jsonify({"error": "Parameters 'days' and 'top_n' must be valid integers."}), 400
        scenario = request.args.get("scenario", "autumn_bloom")
        live = request.args.get("live", "false").lower() == "true"
        raw_zone_id = request.args.get("zone") or None
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id, user_acc=u_acc)
        _use_own_findings(uid)
        try:
            if isinstance(eng, MultiZoneEngine):
                data = eng.find_improving_sectors(
                    species=species,
                    base_date=base_date,
                    days=days,
                    scenario=scenario,
                    use_live_weather=live,
                    top_n=top_n,
                    zone_id=zone_id,
                    custom_circle=custom_circle,
                )
            else:
                data = eng.find_improving_sectors(
                    species=species,
                    base_date=base_date,
                    days=days,
                    scenario=scenario,
                    use_live_weather=live,
                    top_n=top_n,
                    custom_circle=custom_circle,
                )
            resp_data = dict(data)
            if "weather_source_label" in resp_data:
                resp_data["weather_source"] = resp_data["weather_source_label"]
            if custom_zone:
                resp_data["zone_id"] = raw_zone_id
                resp_data["zone_name"] = custom_zone["name"]
            return jsonify(resp_data)
        except ValueError as exc:
            return _bad_request(exc)

    @app.route("/api/forecast", methods=["GET"])
    def forecast():
        uid, _, err = _resolve_auth_context(allow_default_when_global_required=True)
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        species = request.args.get("species", "edulis")
        base_date = request.args.get("date") or date.today().isoformat()
        scenario = request.args.get("scenario", "autumn_bloom")
        raw_zone_id = request.args.get("zone", None)
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id, user_acc=u_acc)
        live = request.args.get("live", "false").lower() == "true"
        lon = request.args.get("lon")
        lat = request.args.get("lat")
        try:
            days = int(request.args.get("days", "10"))
            lon_f = float(lon) if lon is not None else None
            lat_f = float(lat) if lat is not None else None
        except ValueError:
            return jsonify({"error": "Parameters 'days', 'lon', and 'lat' must be valid numbers."}), 400
        if (lon_f is not None and not math.isfinite(lon_f)) or (lat_f is not None and not math.isfinite(lat_f)):
            return jsonify({"error": "Parameters 'lon' and 'lat' must be finite numbers."}), 400
        _use_own_findings(uid)
        try:
            if isinstance(eng, MultiZoneEngine):
                data = eng.forecast_evolution(
                    species=species,
                    base_date=base_date,
                    days=days,
                    scenario=scenario,
                    use_live_weather=live,
                    zone_id=zone_id,
                    lon=lon_f,
                    lat=lat_f,
                    custom_circle=custom_circle,
                )
            else:
                data = eng.forecast_evolution(
                    species=species,
                    base_date=base_date,
                    days=days,
                    scenario=scenario,
                    use_live_weather=live,
                    lon=lon_f,
                    lat=lat_f,
                    custom_circle=custom_circle,
                )
            resp_data = dict(data)
            if "weather_source_label" in resp_data:
                resp_data["weather_source"] = resp_data["weather_source_label"]
            if custom_zone:
                resp_data["zone_id"] = raw_zone_id
                resp_data["zone_name"] = custom_zone["name"]
            return jsonify(resp_data)
        except ValueError as exc:
            return _bad_request(exc)

    @app.route("/api/species", methods=["GET"])
    def list_species():
        def _fmt_es_int(val: float) -> str:
            return f"{int(round(float(val))):,}".replace(",", ".")

        def _fmt_es_dec(val: float) -> str:
            f = float(val)
            if abs(f - round(f)) < 1e-6:
                return str(int(round(f)))
            return f"{f:.1f}".replace(".", ",")

        out_species: Dict[str, Any] = {}
        for k, v in eng.profiles.items():
            el = v.get("elevation_m") or {}
            tc = v.get("soil_temp_c") or {}
            elev_label = (
                f"{_fmt_es_int(el['opt_low'])}–{_fmt_es_int(el['opt_high'])} m"
                if "opt_low" in el and "opt_high" in el
                else ""
            )
            temp_label = (
                f"{_fmt_es_dec(tc['opt_low'])}–{_fmt_es_dec(tc['opt_high'])} °C"
                if "opt_low" in tc and "opt_high" in tc
                else ""
            )
            is_boletus = k in ("edulis", "pinophilus", "aereus", "reticulatus")
            default_guild = (
                "ectomycorrhizal_pine"
                if k == "niscalo"
                else "grassland_eryngium"
                if k == "cardo"
                else "ectomycorrhizal_mixed"
            )
            aliases_raw = v.get("common_aliases") or v.get("aliases") or []
            out_species[k] = {
                "scientific_name": v["scientific_name"],
                "common_name": v["common_name"],
                "summary": v.get("summary", ""),
                "season": v.get("season", ""),
                "season_label": v.get("season_label") or v.get("season", ""),
                "season_months": list(v.get("season_months") or []),
                "habitat": v.get("habitat", ""),
                "image_url": v.get("image_url", f"/static/images/{k}.png"),
                "elev_label": elev_label,
                "temp_label": temp_label,
                "group": v.get("group") or ("boletus" if is_boletus else "otras_setas"),
                "guild": v.get("guild") or default_guild,
                "validation_stage": v.get("validation_stage") or (
                    "modelo_validado" if is_boletus else "modelo_ecologico"
                ),
                "min_cap_cm": v.get("min_cap_cm"),
                "legal_note": v.get("legal_note", ""),
                "common_aliases": [str(a) for a in aliases_raw],
            }
        return jsonify(out_species)

    @app.route("/api/summary", methods=["GET"])
    def summary():
        uid, _, err = _resolve_auth_context(allow_default_when_global_required=True)
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        raw_zone_id = request.args.get("zone", None)
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id, user_acc=u_acc)
        live = request.args.get("live", "false").lower() == "true"
        _use_own_findings(uid)
        try:
            if isinstance(eng, MultiZoneEngine):
                data = eng.get_summary(
                    species=species,
                    target_date=target_date,
                    scenario=scenario,
                    use_live_weather=live,
                    zone_id=zone_id,
                    base_date=base_date,
                    custom_circle=custom_circle,
                )
            else:
                data = eng.get_summary(
                    species=species,
                    target_date=target_date,
                    scenario=scenario,
                    use_live_weather=live,
                    base_date=base_date,
                    custom_circle=custom_circle,
                )
            resp_data = dict(data)
            if "weather_source_label" in resp_data:
                resp_data["weather_source"] = resp_data["weather_source_label"]
            if custom_zone:
                resp_data["zone_id"] = raw_zone_id
                resp_data["pilot_name"] = custom_zone["name"]
                resp_data["zone_name"] = custom_zone["name"]
                resp_data["custom_zone"] = custom_zone
            return jsonify(resp_data)
        except ValueError as exc:
            return _bad_request(exc)

    @app.route("/api/inspect", methods=["GET"])
    def inspect_point():
        uid, _, err = _resolve_auth_context(allow_default_when_global_required=True)
        if err is not None:
            return err
        assert uid is not None
        rl_err = _check_inspect_rate_limit(uid)
        if rl_err is not None:
            return rl_err
        u_acc = _user_account_store(uid)
        try:
            lon = float(request.args["lon"])
            lat = float(request.args["lat"])
        except (KeyError, ValueError):
            return jsonify({"error": "Parameters 'lon' and 'lat' (float) are required."}), 400

        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        try:
            hour_solar = float(request.args.get("hour", "13.0"))
        except ValueError:
            return jsonify({"error": "Parameter 'hour' must be a valid float."}), 400
        if not math.isfinite(hour_solar):
            return jsonify({"error": "Parameter 'hour' must be a finite float."}), 400
        live = request.args.get("live", "false").lower() == "true"
        raw_zone = request.args.get("zone") or None
        zone, _, _ = _resolve_custom_zone_param(raw_zone, user_acc=u_acc)
        _use_own_findings(uid)

        try:
            inspect_kw: Dict[str, Any] = {}
            if isinstance(eng, MultiZoneEngine) and zone:
                inspect_kw["zone_id"] = zone
            data = eng.inspect_point(
                lon=lon,
                lat=lat,
                species=species,
                target_date=target_date,
                scenario=scenario,
                hour_solar=hour_solar,
                use_live_weather=live,
                base_date=base_date,
                public_api=True,
                **inspect_kw,
            )
            return jsonify(data)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/tiles/terrain/<int:z>/<int:x>/<int:y>.png", methods=["GET"])
    def terrain_tile(z: int, x: int, y: int):
        allowed_zones = _parse_zones_param()
        if isinstance(eng, MultiZoneEngine):
            png_bytes = eng.render_terrain_rgb_tile(z, x, y, allowed_zones=allowed_zones)
        else:
            png_bytes = eng.render_terrain_rgb_tile(z, x, y)
        return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": "public, max-age=3600"})

    @app.route("/tiles/layer/<string:layer>/<int:z>/<int:x>/<int:y>.png", methods=["GET"])
    def layer_tile(layer: str, z: int, x: int, y: int):
        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        try:
            hour_solar = float(request.args.get("hour", "13.0"))
        except ValueError:
            return jsonify({"error": "Parameter 'hour' must be a valid float."}), 400
        if not math.isfinite(hour_solar):
            return jsonify({"error": "Parameter 'hour' must be a finite float."}), 400
        live = request.args.get("live", "false").lower() == "true"
        hide_prohibited = request.args.get("hide_prohibited", "true").lower() == "true"
        allowed_zones = _parse_zones_param()
        # A tile is personal only when its address says so. Browsers keep tiles by address, and two accounts can
        # share a computer: the same address must never mean two different maps.
        cache_control = "private, max-age=300"
        version = request.args.get("pm", "")
        if version and layer in PERSONAL_LAYERS:
            uid, _, err = _resolve_auth_context(allow_default_when_global_required=True)
            try:
                current = err is None and uid is not None and _use_own_findings(uid, version)
            except (StorageUnavailable, AuthError):
                current = False  # better the shared map than no map
            if not current:
                cache_control = "no-store"

        try:
            if isinstance(eng, MultiZoneEngine):
                png_bytes = eng.render_layer_tile(
                    layer=layer,
                    z=z,
                    x=x,
                    y=y,
                    species=species,
                    target_date=target_date,
                    scenario=scenario,
                    hour_solar=hour_solar,
                    use_live_weather=live,
                    hide_prohibited=hide_prohibited,
                    base_date=base_date,
                    allowed_zones=allowed_zones,
                )
            else:
                png_bytes = eng.render_layer_tile(
                    layer=layer,
                    z=z,
                    x=x,
                    y=y,
                    species=species,
                    target_date=target_date,
                    scenario=scenario,
                    hour_solar=hour_solar,
                    use_live_weather=live,
                    hide_prohibited=hide_prohibited,
                    base_date=base_date,
                )
            return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": cache_control})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/audit-report", methods=["POST"])
    def audit_report():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_acc = _user_account_store(uid)
        payload = request.get_json(silent=True) or {}
        raw_points = payload.get("points")
        if not isinstance(raw_points, list) or len(raw_points) == 0:
            return jsonify({"error": "Selecciona al menos 1 punto para generar el informe."}), 400
        if len(raw_points) > 25:
            return jsonify({"error": "Máximo 25 puntos por informe PDF."}), 400

        clean_points = []
        for idx, pt in enumerate(raw_points, start=1):
            if not isinstance(pt, dict):
                return jsonify({"error": f"Punto #{idx} inválido."}), 400
            try:
                lon = float(pt["lon"])
                lat = float(pt["lat"])
            except (KeyError, TypeError, ValueError):
                return jsonify({"error": f"Punto #{idx} requiere campos 'lon' y 'lat' numéricos."}), 400
            pt_dict = {
                "lon": lon,
                "lat": lat,
                "label": str(pt.get("label") or f"Setal P{idx}"),
            }
            if pt.get("month") is not None and pt.get("month") != "":
                try:
                    pt_dict["month"] = int(pt["month"])
                except (TypeError, ValueError):
                    pass
            if pt.get("time_slot"):
                pt_dict["time_slot"] = str(pt["time_slot"]).strip().lower()
            clean_points.append(pt_dict)

        species = str(payload.get("species", "edulis"))
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400

        target_date = str(payload.get("date") or date.today().isoformat())[:10]
        try:
            hour_solar = float(payload.get("hour", 13.0))
        except (TypeError, ValueError):
            hour_solar = 13.0
        raw_month = payload.get("month")
        default_month = None
        if raw_month is not None and raw_month != "":
            try:
                default_month = int(raw_month)
            except (TypeError, ValueError):
                default_month = None
        default_time_slot = str(payload.get("time_slot") or "mediodia").strip().lower()

        try:
            from ..reports.audit_pdf import evaluate_audit_points, generate_audit_report_pdf

            audit_data = evaluate_audit_points(
                eng=eng,
                points=clean_points,
                species=species,
                target_date=target_date,
                scenario="climatology",
                hour_solar=hour_solar,
                use_live_weather=False,
                default_month=default_month,
                default_time_slot=default_time_slot,
            )
            if request.args.get("format", "pdf").lower() == "json":
                return jsonify(audit_data)

            pdf_bytes = generate_audit_report_pdf(audit_data)
            saved = u_acc.save_report(audit_data, pdf_bytes)
            return Response(
                pdf_bytes,
                mimetype="application/pdf",
                headers={
                    "Content-Disposition": 'attachment; filename="Boletaria_Auditoria_Setales.pdf"',
                    "Cache-Control": "no-store",
                    "X-Boletaria-Report-Id": saved["id"],
                },
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/metrics/permit-funnel", methods=["POST"])
    def record_permit_funnel_metric():
        too_many = _check_inspect_rate_limit("permit-funnel")
        if too_many is not None:
            return too_many
        payload = request.get_json(silent=True) or {}
        try:
            recorded = permit_funnel_store.record(
                step=payload.get("step", ""),
                surface=payload.get("surface", "web"),
                coto=payload.get("coto", ""),
                portal_host=payload.get("portal_host", ""),
                flow_id=payload.get("flow_id", ""),
                has_document=bool(payload.get("has_document", False)),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except StorageUnavailable:
            # Telemetry must never block the user from buying or saving a permit
            return jsonify({"ok": False, "recorded": False}), 202
        return jsonify({"ok": True, "recorded": recorded}), 202

    # ------------------------------------------------------------------ /dev
    @app.route("/dev", methods=["GET"])
    def dev_console():
        return send_from_directory(str(web_dir), "dev.html")

    @app.route("/api/dev/overview", methods=["GET"])
    def dev_overview():
        return jsonify(build_overview(d_store.data_dir))

    @app.route("/api/dev/permit-funnel", methods=["GET"])
    def dev_permit_funnel():
        return jsonify(permit_funnel_store.summary())

    @app.route("/api/dev/users-pins", methods=["GET"])
    def dev_users_pins():
        return jsonify(build_users_and_pins(acc_store, store, d_store))

    @app.route("/api/dev/internal-pins", methods=["POST"])
    def dev_add_internal_pin():
        payload = request.get_json(silent=True) or {}
        if "lon" not in payload or "lat" not in payload:
            return jsonify({"error": "Parameters 'lon' and 'lat' are required."}), 400
        try:
            created = d_store.add_internal_pin(
                species=payload.get("species", "edulis"),
                lon=payload["lon"],
                lat=payload["lat"],
                target_date=payload.get("date"),
                zone=payload.get("zone") or payload.get("zone_id"),
                found=bool(payload.get("found", True)),
                verified_by=payload.get("verified_by", "Equipo Boletaria"),
                confidence_tag=payload.get("confidence_tag", "verificada_campo"),
                soil_moisture_obs=payload.get("soil_moisture_obs"),
                soil_temp_obs=payload.get("soil_temp_obs"),
                soil_ph_obs=payload.get("soil_ph_obs"),
                notes=payload.get("notes", ""),
            )
            return jsonify({"pin": created, "internal_pins": d_store.list_internal_pins()}), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/dev/internal-pins/<pin_id>", methods=["DELETE"])
    def dev_delete_internal_pin(pin_id: str):
        if not d_store.delete_internal_pin(pin_id):
            return jsonify({"error": "Chincheta interna no encontrada."}), 404
        return jsonify({"deleted": True, "id": pin_id, "internal_pins": d_store.list_internal_pins()})

    @app.route("/api/dev/pin-audit", methods=["GET"])
    def dev_pin_audit():
        return jsonify(build_pin_audit(eng, store, d_store))

    @app.route("/api/dev/pin-audit/<int:finding_id>/decision", methods=["POST"])
    def dev_pin_audit_decision(finding_id: int):
        if not any(int(f["id"]) == finding_id for f in list_all_admin_findings(store)):
            return jsonify({"error": "Hallazgo no encontrado."}), 404
        payload = request.get_json(silent=True) or {}
        try:
            rec = d_store.set_pin_decision(
                finding_id=finding_id,
                decision=payload.get("decision", ""),
                reviewer=payload.get("reviewer", "dev-team"),
                note=payload.get("note", ""),
            )
            return jsonify({"decision": rec, "summary": build_pin_audit(eng, store, d_store)["summary"]})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/dev/active-learning", methods=["GET"])
    def dev_active_learning():
        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or None
        try:
            return jsonify(build_active_learning(eng, d_store, species=species, target_date=target_date))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/dev/rainfall-history", methods=["GET"])
    def dev_rainfall_history():
        zone = request.args.get("zone", "all")
        raw_year = request.args.get("year")
        year_int: Optional[int] = None
        if raw_year not in (None, ""):
            try:
                year_int = int(raw_year)
            except ValueError:
                return jsonify({"error": "El parámetro 'year' debe ser entero."}), 400
        try:
            return jsonify(build_rainfall_history(d_store.data_dir, zone_id=zone, year=year_int))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/dev/rainfall-history.csv", methods=["GET"])
    def dev_rainfall_history_csv():
        zone = request.args.get("zone", "all")
        raw_year = request.args.get("year")
        year_int: Optional[int] = None
        if raw_year not in (None, ""):
            try:
                year_int = int(raw_year)
            except ValueError:
                return jsonify({"error": "El parámetro 'year' debe ser entero."}), 400
        try:
            hist = build_rainfall_history(d_store.data_dir, zone_id=zone, year=year_int)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        csv_text = rainfall_history_to_csv(hist)
        sel_yr = hist.get("selected_year") or "all"
        return Response(
            csv_text,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="boletaria_aemet_{zone}_{sel_yr}.csv"',
                "Cache-Control": "no-store",
            },
        )

    @app.route("/api/dev/deepmind-forecasts", methods=["GET"])
    def dev_deepmind_forecasts():
        return jsonify(build_deepmind_forecasts_payload(d_store))

    @app.route("/api/dev/deepmind-forecasts/snapshot", methods=["POST"])
    def dev_deepmind_snapshot():
        payload = request.get_json(silent=True) or {}
        mode = str(payload.get("mode") or "capture").strip().lower()
        try:
            if mode == "capture":
                created = capture_deepmind_snapshot(
                    eng=eng,
                    dev_store=d_store,
                    zone_id=str(payload.get("zone") or payload.get("zone_id") or "guadarrama_lozoya"),
                    species=str(payload.get("species") or "edulis"),
                    model_name=str(payload.get("model_name") or "WeatherNext 3"),
                    base_date=payload.get("date") or payload.get("init_date"),
                    days=int(payload.get("days", 10)),
                    use_live=bool(payload.get("live", False)),
                    notes=str(payload.get("notes") or ""),
                )
            elif mode == "manual":
                created = create_manual_deepmind_snapshot(
                    dev_store=d_store,
                    model_name=str(payload.get("model_name") or "WeatherNext 3"),
                    zone_id=str(payload.get("zone_id") or payload.get("zone") or "guadarrama_lozoya"),
                    species=str(payload.get("species") or "edulis"),
                    init_date=str(payload.get("init_date") or payload.get("date") or date.today().isoformat()),
                    days=payload.get("days") or [],
                    notes=str(payload.get("notes") or ""),
                )
            else:
                return jsonify({"error": f"Unknown mode '{mode}'. Use 'capture' or 'manual'."}), 400
            return jsonify({"snapshot": created}), 201
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/dev/deepmind-forecasts/<snap_id>", methods=["DELETE"])
    def dev_delete_deepmind_snapshot(snap_id: str):
        if not d_store.delete_deepmind_snapshot(snap_id):
            return jsonify({"error": "Snapshot no encontrado."}), 404
        return jsonify({"deleted": True, "id": snap_id})

    # ------------------------------------------------------------ Recolector+
    def _parse_opt_float(raw: Any) -> Optional[float]:
        if raw in (None, ""):
            return None
        val = float(raw)
        if not math.isfinite(val):
            raise ValueError("Coordenada numérica no válida.")
        return val

    @app.route("/api/recolector/status", methods=["GET"])
    def recolector_status():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_rec = _user_recolector_service(uid)
        plan_override = request.args.get("plan") or None
        if _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook():
            plan_override = None
        return jsonify(u_rec.get_status(plan_override=plan_override))

    @app.route("/api/recolector/daily-brief", methods=["POST"])
    def recolector_daily_brief():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_rec = _user_recolector_service(uid)
        payload = request.get_json(silent=True) or {}
        plan_override = payload.get("plan") or None
        if _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook():
            plan_override = None
        try:
            lon_f = _parse_opt_float(payload.get("lon"))
            lat_f = _parse_opt_float(payload.get("lat"))
            result = u_rec.generate_daily_brief(
                zone_id=payload.get("zone") or payload.get("zone_id") or None,
                date_iso=payload.get("date") or payload.get("date_iso") or None,
                species=payload.get("species") or None,
                scenario=str(payload.get("scenario") or "autumn_bloom"),
                use_live_weather=bool(payload.get("live", False)),
                lon=lon_f,
                lat=lat_f,
                plan_override=plan_override,
            )
            return jsonify(result)
        except QuotaExceededError as exc:
            return jsonify({"error": str(exc), "quota": exc.quota}), 429
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/recolector/chat", methods=["POST"])
    def recolector_chat():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_rec = _user_recolector_service(uid)
        payload = request.get_json(silent=True) or {}
        plan_override = payload.get("plan") or None
        if _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook():
            plan_override = None
        try:
            lon_f = _parse_opt_float(payload.get("lon"))
            lat_f = _parse_opt_float(payload.get("lat"))
            result = u_rec.chat(
                message=str(payload.get("message") or ""),
                preset_id=payload.get("preset") or payload.get("preset_id") or payload.get("action") or None,
                zone_id=payload.get("zone") or payload.get("zone_id") or None,
                date_iso=payload.get("date") or payload.get("date_iso") or None,
                species=payload.get("species") or None,
                scenario=str(payload.get("scenario") or "autumn_bloom"),
                use_live_weather=bool(payload.get("live", False)),
                lon=lon_f,
                lat=lat_f,
                plan_override=plan_override,
                memory=payload.get("memory"),
            )
            return jsonify(result)
        except QuotaExceededError as exc:
            return jsonify({"error": str(exc), "quota": exc.quota}), 429
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/recolector/vision", methods=["POST"])
    def recolector_vision():
        uid, err = _current_user_id()
        if err is not None:
            return err
        assert uid is not None
        u_rec = _user_recolector_service(uid)
        image_bytes: bytes = b""
        filename = "campo.jpg"
        zone_id = None
        species = None
        date_iso = None
        plan_override = None

        if request.files:
            up = request.files.get("file") or request.files.get("image") or next(iter(request.files.values()), None)
            if up is not None:
                filename = up.filename or filename
                image_bytes = up.read()
            zone_id = request.form.get("zone") or request.form.get("zone_id") or None
            species = request.form.get("species") or None
            date_iso = request.form.get("date") or request.form.get("date_iso") or None
            plan_override = request.form.get("plan") or None
        else:
            payload = request.get_json(silent=True) or {}
            raw_b64 = str(payload.get("image_base64") or payload.get("image") or "").strip()
            if raw_b64:
                if "," in raw_b64 and raw_b64.lower().startswith("data:"):
                    raw_b64 = raw_b64.split(",", 1)[1]
                try:
                    image_bytes = base64.b64decode(raw_b64, validate=True)
                except Exception:
                    return jsonify({"error": "Imagen base64 inválida."}), 400
            filename = str(payload.get("filename") or filename)
            zone_id = payload.get("zone") or payload.get("zone_id") or None
            species = payload.get("species") or None
            date_iso = payload.get("date") or payload.get("date_iso") or None
            plan_override = payload.get("plan") or None

        if _env_flag("BOLETARIA_LOCK_PLAN_SWITCH", False) and not _is_admin_or_webhook():
            plan_override = None

        try:
            result = u_rec.analyze_photo(
                image_bytes=image_bytes,
                filename=filename,
                zone_id=zone_id,
                species=species,
                date_iso=date_iso,
                plan_override=plan_override,
            )
            return jsonify(result)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    return app

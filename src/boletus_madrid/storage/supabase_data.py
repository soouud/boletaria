"""User data in Supabase Postgres, through its REST API (PostgREST).

Cloud Run wipes the container disk whenever an instance stops, so nothing a user saves may live only there.

Two rules keep the data safe:

- A failed read raises. It must never look like "this user has nothing yet", or the next write would replace
  the real account with an empty one.
- Every document carries a version. A write only lands on the version it read, so two instances editing the
  same account cannot erase each other's changes: the loser reads again and repeats its change.
"""

from __future__ import annotations

import copy
import functools
import json
import logging
import os
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
from urllib.parse import urlencode
import urllib.request
from uuid import UUID

logger = logging.getLogger("boletus_madrid.storage")

PAGE_SIZE = 1000  # Supabase returns at most 1,000 rows per request
MAX_CONFLICT_RETRIES = 6


class StorageUnavailable(RuntimeError):
    """Supabase did not answer, or answered something that cannot be trusted."""


class UnknownUserError(RuntimeError):
    """The session is valid but its user no longer exists in Supabase Auth."""


class DocumentConflict(RuntimeError):
    """Someone else saved the document after it was read."""


def is_uuid(value: Any) -> bool:
    try:
        return str(UUID(str(value))) == str(value).lower()
    except (ValueError, AttributeError, TypeError):
        return False


class SupabaseRest:
    """Minimal PostgREST client. It uses the service key, so callers must always filter by user_id themselves."""

    def __init__(self, url: str, key: str, timeout_seconds: float = 8.0):
        self.url = str(url or "").strip().rstrip("/")
        self.key = str(key or "").strip()
        self.timeout_seconds = float(timeout_seconds)
        if not self.url or not self.key:
            raise RuntimeError("Faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY.")

    def _headers(self, prefer: str = "") -> Dict[str, str]:
        headers = {"apikey": self.key, "Accept": "application/json", "Content-Type": "application/json"}
        if not self.key.startswith("sb_"):  # new opaque keys are rejected as Bearer tokens
            headers["Authorization"] = f"Bearer {self.key}"
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def request(
        self, method: str, table: str, params: Optional[Dict[str, str]] = None, body: Any = None, prefer: str = "",
    ) -> Any:
        url = f"{self.url}/rest/v1/{table}"
        if params:
            url += "?" + urlencode(params)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        attempts = 2 if method == "GET" else 1  # a write may have landed even if the answer was lost
        for attempt in range(1, attempts + 1):
            req = urllib.request.Request(url, data=data, method=method, headers=self._headers(prefer))
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else None
            except urllib.error.HTTPError as exc:
                self._raise_for(exc, method, table)
            except (OSError, ValueError) as exc:
                if attempt == attempts:
                    logger.error("Supabase %s %s: %s", method, table, type(exc).__name__)
                    raise StorageUnavailable("Supabase no responde.") from exc

    @staticmethod
    def _raise_for(exc: urllib.error.HTTPError, method: str, table: str) -> None:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            err = json.loads(raw)
        except ValueError:
            err = {}
        code = str(err.get("code") or "") if isinstance(err, dict) else ""
        if code == "23505":  # unique_violation
            raise DocumentConflict(table) from exc
        if code == "23503":  # foreign_key_violation: the user was deleted
            raise UnknownUserError("La cuenta ya no existe.") from exc
        if code.startswith("22") or code == "23514":  # malformed value or failed CHECK
            raise ValueError("Alguno de los datos no es válido.") from exc
        # The database message can quote the user's data, so only its code reaches the log
        logger.error("Supabase %s %s: HTTP %s, código %s", method, table, exc.code, code or "?")
        raise StorageUnavailable(f"Supabase respondió con un error ({exc.code}).") from exc

    def select_all(self, table: str, params: Dict[str, str]) -> List[Dict[str, Any]]:
        """Every matching row. `params` must include a unique `order`, or pages could overlap."""
        rows: List[Dict[str, Any]] = []
        while True:
            page = self.request("GET", table, {**params, "limit": str(PAGE_SIZE), "offset": str(len(rows))})
            if not isinstance(page, list):
                raise StorageUnavailable("Supabase devolvió una respuesta inesperada.")
            rows.extend(page)
            if len(page) < PAGE_SIZE:
                return rows


class SupabaseDocuments:
    """Versioned JSON documents in `public.app_documents`."""

    TABLE = "app_documents"

    def __init__(self, rest: SupabaseRest):
        self.rest = rest

    @staticmethod
    def _request_cache() -> Optional[Dict[str, Tuple[Any, int]]]:
        """One page load reads the same account several times; ask Supabase once per HTTP request."""
        from flask import g, has_request_context

        if not has_request_context():
            return None
        if "_supabase_documents" not in g:
            g._supabase_documents = {}
        return g._supabase_documents

    def get(self, key: str) -> Tuple[Optional[Dict[str, Any]], int]:
        """Return (data, version), or (None, 0) when the document does not exist."""
        cache = self._request_cache()
        if cache is not None and key in cache:
            data, version = cache[key]
            return copy.deepcopy(data), version
        rows = self.rest.request("GET", self.TABLE, {"key": f"eq.{key}", "select": "data,version"})
        if not isinstance(rows, list):
            raise StorageUnavailable("Supabase devolvió una respuesta inesperada.")
        data, version = (rows[0]["data"], int(rows[0]["version"])) if rows else (None, 0)
        if data is not None and not isinstance(data, dict):
            raise StorageUnavailable("El documento guardado no tiene el formato esperado.")
        if cache is not None:
            cache[key] = (copy.deepcopy(data), version)
        return data, version

    def put(self, key: str, data: Dict[str, Any], version: int, user_id: Optional[str] = None) -> int:
        """Save over `version` (0 = create). Raises DocumentConflict if it changed meanwhile."""
        cache = self._request_cache()
        if cache is not None:
            cache.pop(key, None)
        if version <= 0:
            self.rest.request(
                "POST", self.TABLE, body={"key": key, "user_id": user_id, "data": data, "version": 1},
                prefer="return=minimal",
            )
            new_version = 1
        else:
            new_version = version + 1
            rows = self.rest.request(
                "PATCH", self.TABLE, {"key": f"eq.{key}", "version": f"eq.{version}", "select": "version"},
                body={"data": data, "version": new_version}, prefer="return=representation",
            )
            if not rows:
                raise DocumentConflict(key)
        if cache is not None:
            cache[key] = (copy.deepcopy(data), new_version)
        return new_version

    def delete(self, key: str) -> bool:
        cache = self._request_cache()
        if cache is not None:
            cache.pop(key, None)
        rows = self.rest.request(
            "DELETE", self.TABLE, {"key": f"eq.{key}", "select": "key"}, prefer="return=representation",
        )
        return bool(rows)


def retry_on_conflict(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Repeat a whole read-change-write when another instance saved in between."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        for _ in range(MAX_CONFLICT_RETRIES):
            try:
                return fn(*args, **kwargs)
            except DocumentConflict:
                continue
        raise StorageUnavailable("Hay demasiados cambios a la vez en esta cuenta. Inténtalo de nuevo.")

    return wrapper


def supabase_enabled() -> bool:
    return os.environ.get("BOLETARIA_STORAGE_BACKEND", "").strip().lower() == "supabase"


def documents_from_env() -> Optional[SupabaseDocuments]:
    """Client for the configured project, or None when the app stores data on local disk (development)."""
    if not supabase_enabled():
        return None
    # A missing key raises: starting up and saving to a disk that gets wiped would lose data in silence
    return SupabaseDocuments(
        SupabaseRest(os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""))
    )

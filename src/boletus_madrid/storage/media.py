"""Unified cloud & local media storage backend for Boletaria.

Supports:
- ``BOLETARIA_STORAGE_BACKEND=local`` (default): stores media under ``DATA_DIR/media``
- ``BOLETARIA_STORAGE_BACKEND=supabase``: Supabase Storage REST API (upload, download, delete, signed URLs)
- ``BOLETARIA_STORAGE_BACKEND=gcs``: Google Cloud Storage JSON/XML REST API (upload, download, delete, URL helpers)

Zero mandatory third-party dependencies (pure Python stdlib).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import time
from typing import Any, Dict, List, Optional
import urllib.error
from urllib.parse import quote, urlencode
import urllib.request

from ..config import DATA_DIR

VALID_BACKENDS = ("local", "supabase", "gcs")


class MediaStorageError(RuntimeError):
    """Raised when a storage operation fails or is misconfigured."""


class MediaStorage:
    """Unified storage interface for permits, vision images, and audit PDFs."""

    def __init__(
        self,
        backend: Optional[str] = None,
        local_root: Optional[Path] = None,
        *,
        supabase_url: Optional[str] = None,
        supabase_key: Optional[str] = None,
        supabase_bucket: Optional[str] = None,
        gcs_bucket: Optional[str] = None,
        gcs_access_token: Optional[str] = None,
        gcs_public_base_url: Optional[str] = None,
        timeout_seconds: float = 15.0,
    ):
        raw_backend = (backend or os.environ.get("BOLETARIA_STORAGE_BACKEND") or "local").strip().lower()
        if raw_backend not in VALID_BACKENDS:
            raise ValueError(
                f"Unsupported BOLETARIA_STORAGE_BACKEND '{raw_backend}'. Expected one of: {', '.join(VALID_BACKENDS)}."
            )
        self.backend = raw_backend
        self.local_root = Path(local_root) if local_root is not None else (DATA_DIR / "media")
        self.timeout_seconds = float(timeout_seconds)

        # Supabase Storage configuration
        self.supabase_url = (supabase_url or os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
        self.supabase_key = (
            supabase_key
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
            or os.environ.get("SUPABASE_API_KEY")
            or ""
        ).strip()
        self.supabase_bucket = (
            supabase_bucket
            or os.environ.get("SUPABASE_STORAGE_BUCKET")
            or "boletaria-media"
        ).strip()

        # Google Cloud Storage configuration
        self.gcs_bucket = (
            gcs_bucket
            or os.environ.get("BOLETARIA_GCS_BUCKET")
            or os.environ.get("GCS_BUCKET")
            or ""
        ).strip()
        self.gcs_access_token = (
            gcs_access_token
            or os.environ.get("BOLETARIA_GCS_ACCESS_TOKEN")
            or os.environ.get("GCS_ACCESS_TOKEN")
            or ""
        ).strip()
        self.gcs_public_base_url = (
            gcs_public_base_url
            or os.environ.get("GCS_PUBLIC_BASE_URL")
            or "https://storage.googleapis.com"
        ).strip().rstrip("/")

        if self.backend == "local":
            self.local_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_key(key: str) -> str:
        """Normalize and validate an object key against path traversal."""
        raw = str(key or "").strip().replace("\\", "/")
        parts = [p for p in raw.split("/") if p not in ("", ".")]
        if not parts or any(p == ".." for p in parts):
            raise ValueError(f"Invalid media storage key: {key!r}")
        return "/".join(parts)

    def _local_path(self, key: str) -> Path:
        clean = self.sanitize_key(key)
        dest = (self.local_root / clean).resolve()
        root = self.local_root.resolve()
        if dest != root and root not in dest.parents:
            raise ValueError(f"Media key escapes local root: {key!r}")
        return dest

    def _require_supabase_config(self) -> None:
        if not self.supabase_url or not self.supabase_key or not self.supabase_bucket:
            raise MediaStorageError(
                "Supabase Storage requires SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, and SUPABASE_STORAGE_BUCKET."
            )

    def _require_gcs_config(self) -> None:
        if not self.gcs_bucket:
            raise MediaStorageError("GCS Storage requires GCS_BUCKET (or BOLETARIA_GCS_BUCKET).")

    def _supabase_headers(
        self,
        content_type: Optional[str] = None,
        extra: Optional[Dict[str, str]] = None,
    ) -> Dict[str, str]:
        """Build auth headers compatible with both legacy service_role JWTs and new sb_secret_ keys."""
        headers: Dict[str, str] = {"apikey": self.supabase_key}
        if not self.supabase_key.startswith("sb_"):
            headers["Authorization"] = f"Bearer {self.supabase_key}"
        if content_type:
            headers["Content-Type"] = content_type
        if extra:
            headers.update(extra)
        return headers

    def _gcs_headers(self, content_type: Optional[str] = None) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self.gcs_access_token:
            headers["Authorization"] = f"Bearer {self.gcs_access_token}"
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def info(self) -> Dict[str, Any]:
        """Return non-secret configuration metadata for health/diagnostics."""
        if self.backend == "local":
            return {"backend": "local", "local_root": str(self.local_root), "configured": True}
        if self.backend == "supabase":
            return {
                "backend": "supabase",
                "bucket": self.supabase_bucket,
                "configured": bool(self.supabase_url and self.supabase_key and self.supabase_bucket),
            }
        return {
            "backend": "gcs",
            "bucket": self.gcs_bucket,
            "configured": bool(self.gcs_bucket),
        }

    @staticmethod
    def _is_not_found(exc: urllib.error.HTTPError) -> bool:
        """Supabase Storage answers a missing object with HTTP 400 and the real 404 inside the body."""
        if exc.code == 404:
            return True
        if exc.code != 400:
            return False
        try:
            body = json.loads(exc.read().decode("utf-8", errors="replace"))
        except ValueError:
            return False
        return isinstance(body, dict) and (
            str(body.get("statusCode")) == "404" or str(body.get("error")).lower() in ("not_found", "nosuchkey")
        )

    # ------------------------------------------------------------------ put
    def put_bytes(
        self,
        key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> Dict[str, Any]:
        clean = self.sanitize_key(key)
        payload = bytes(data or b"")

        if self.backend == "local":
            dest = self._local_path(clean)
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".tmp")
            tmp.write_bytes(payload)
            tmp.replace(dest)
            return {
                "backend": "local",
                "key": clean,
                "size": len(payload),
                "content_type": content_type,
                "path": str(dest),
            }

        if self.backend == "supabase":
            self._require_supabase_config()
            encoded_key = quote(clean, safe="/")
            url = f"{self.supabase_url}/storage/v1/object/{quote(self.supabase_bucket, safe='')}/{encoded_key}"
            req = urllib.request.Request(
                url,
                data=payload,
                method="POST",
                headers=self._supabase_headers(
                    content_type=content_type,
                    extra={"x-upsert": "true"},
                ),
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    body = resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")
                raise MediaStorageError(f"Supabase upload failed ({exc.code}): {detail}") from exc
            except Exception as exc:
                raise MediaStorageError(f"Supabase upload failed: {exc}") from exc
            return {
                "backend": "supabase",
                "bucket": self.supabase_bucket,
                "key": clean,
                "size": len(payload),
                "content_type": content_type,
                "response": body,
            }

        # GCS
        self._require_gcs_config()
        url = (
            f"https://storage.googleapis.com/upload/storage/v1/b/{quote(self.gcs_bucket, safe='')}/o"
            f"?{urlencode({'uploadType': 'media', 'name': clean})}"
        )
        req = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers=self._gcs_headers(content_type=content_type),
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise MediaStorageError(f"GCS upload failed ({exc.code}): {detail}") from exc
        except Exception as exc:
            raise MediaStorageError(f"GCS upload failed: {exc}") from exc
        return {
            "backend": "gcs",
            "bucket": self.gcs_bucket,
            "key": clean,
            "size": len(payload),
            "content_type": content_type,
            "response": body,
        }

    # ------------------------------------------------------------------ get
    def get_bytes(self, key: str) -> Optional[bytes]:
        clean = self.sanitize_key(key)

        if self.backend == "local":
            path = self._local_path(clean)
            if not path.exists() or not path.is_file():
                return None
            return path.read_bytes()

        if self.backend == "supabase":
            self._require_supabase_config()
            encoded_key = quote(clean, safe="/")
            url = f"{self.supabase_url}/storage/v1/object/{quote(self.supabase_bucket, safe='')}/{encoded_key}"
            req = urllib.request.Request(
                url,
                method="GET",
                headers=self._supabase_headers(),
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    return resp.read()
            except urllib.error.HTTPError as exc:
                if self._is_not_found(exc):
                    return None
                raise MediaStorageError(f"Supabase download failed ({exc.code}).") from exc
            except Exception as exc:
                raise MediaStorageError(f"Supabase download failed: {exc}") from exc

        # GCS
        self._require_gcs_config()
        url = (
            f"https://storage.googleapis.com/storage/v1/b/{quote(self.gcs_bucket, safe='')}"
            f"/o/{quote(clean, safe='')}?alt=media"
        )
        req = urllib.request.Request(url, method="GET", headers=self._gcs_headers())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise MediaStorageError(f"GCS download failed ({exc.code}).") from exc
        except Exception as exc:
            raise MediaStorageError(f"GCS download failed: {exc}") from exc

    # ------------------------------------------------------------------ exists & delete
    def exists(self, key: str) -> bool:
        clean = self.sanitize_key(key)
        if self.backend == "local":
            return self._local_path(clean).is_file()
        return self.get_bytes(clean) is not None

    def delete(self, key: str) -> bool:
        clean = self.sanitize_key(key)

        if self.backend == "local":
            path = self._local_path(clean)
            if not path.exists():
                return False
            try:
                path.unlink()
                return True
            except OSError:
                return False

        if self.backend == "supabase":
            self._require_supabase_config()
            encoded_key = quote(clean, safe="/")
            url = f"{self.supabase_url}/storage/v1/object/{quote(self.supabase_bucket, safe='')}/{encoded_key}"
            req = urllib.request.Request(
                url,
                method="DELETE",
                headers=self._supabase_headers(),
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds):
                    return True
            except urllib.error.HTTPError as exc:
                if self._is_not_found(exc):
                    return False
                raise MediaStorageError(f"Supabase delete failed ({exc.code}).") from exc
            except Exception as exc:
                raise MediaStorageError(f"Supabase delete failed: {exc}") from exc

        # GCS
        self._require_gcs_config()
        url = (
            f"https://storage.googleapis.com/storage/v1/b/{quote(self.gcs_bucket, safe='')}"
            f"/o/{quote(clean, safe='')}"
        )
        req = urllib.request.Request(url, method="DELETE", headers=self._gcs_headers())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds):
                return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return False
            raise MediaStorageError(f"GCS delete failed ({exc.code}).") from exc
        except Exception as exc:
            raise MediaStorageError(f"GCS delete failed: {exc}") from exc

    def _supabase_list(self, prefix: str) -> List[str]:
        """Every object key under a folder. Supabase lists one level at a time; folders have no id."""
        url = f"{self.supabase_url}/storage/v1/object/list/{quote(self.supabase_bucket, safe='')}"
        keys: List[str] = []
        offset = 0
        while True:
            body = json.dumps({"prefix": prefix, "limit": 100, "offset": offset}).encode("utf-8")
            req = urllib.request.Request(
                url, data=body, method="POST", headers=self._supabase_headers(content_type="application/json"),
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    page = json.loads(resp.read().decode("utf-8"))
            except Exception as exc:
                raise MediaStorageError(f"Supabase list failed: {type(exc).__name__}") from exc
            for item in page:
                full = f"{prefix}/{item['name']}"
                keys.extend(self._supabase_list(full) if item.get("id") is None else [full])
            if len(page) < 100:
                return keys
            offset += len(page)

    def delete_prefix(self, prefix: str) -> int:
        """Delete everything under a folder (used when a user deletes their account)."""
        clean = self.sanitize_key(prefix)
        if self.backend == "local":
            root = self._local_path(clean)
            count = sum(1 for p in root.rglob("*") if p.is_file()) if root.is_dir() else 0
            shutil.rmtree(root, ignore_errors=True)
            return count
        if self.backend == "supabase":
            self._require_supabase_config()
            keys = self._supabase_list(clean)
            return sum(1 for key in keys if self.delete(key))
        raise MediaStorageError("delete_prefix no está disponible en GCS.")

    # ------------------------------------------------------------------ signed URLs
    def get_signed_url(self, key: str, expires_in: int = 3600) -> str:
        """Return a signed or accessible download URL for the stored media object."""
        clean = self.sanitize_key(key)
        ttl = max(1, int(expires_in))

        if self.backend == "local":
            exp = int(time.time()) + ttl
            secret = (os.environ.get("BOLETARIA_JWT_SECRET") or "boletaria-local-media").encode("utf-8")
            sig = hmac.new(secret, f"{clean}:{exp}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
            return f"/media/{quote(clean, safe='/')}?exp={exp}&sig={sig}"

        if self.backend == "supabase":
            self._require_supabase_config()
            encoded_key = quote(clean, safe="/")
            url = f"{self.supabase_url}/storage/v1/object/sign/{quote(self.supabase_bucket, safe='')}/{encoded_key}"
            body = json.dumps({"expiresIn": ttl}).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=body,
                method="POST",
                headers=self._supabase_headers(content_type="application/json"),
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")
                raise MediaStorageError(f"Supabase signed URL failed ({exc.code}): {detail}") from exc
            except Exception as exc:
                raise MediaStorageError(f"Supabase signed URL failed: {exc}") from exc

            signed_path = str(data.get("signedURL") or data.get("signedUrl") or "")
            if not signed_path:
                raise MediaStorageError("Supabase signed URL response missing 'signedURL'.")
            if signed_path.startswith("http://") or signed_path.startswith("https://"):
                return signed_path
            if signed_path.startswith("/storage/v1"):
                return f"{self.supabase_url}{signed_path}"
            if not signed_path.startswith("/"):
                signed_path = "/" + signed_path
            return f"{self.supabase_url}/storage/v1{signed_path}"

        # GCS
        self._require_gcs_config()
        encoded_key = quote(clean, safe="/")
        base_url = f"{self.gcs_public_base_url}/{quote(self.gcs_bucket, safe='')}/{encoded_key}"
        signing_secret = os.environ.get("BOLETARIA_GCS_SIGNING_SECRET", "").strip()
        if signing_secret:
            exp = int(time.time()) + ttl
            sig = hmac.new(
                signing_secret.encode("utf-8"),
                f"{self.gcs_bucket}/{clean}:{exp}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return f"{base_url}?{urlencode({'expires': exp, 'signature': sig})}"
        return base_url

"""Local persistent JSON store for Boletaria Studio user accounts and avatars."""

from datetime import date, datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import threading
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from PIL import Image, ImageOps

from ..config import DATA_DIR
from ..storage import MediaStorage, MediaStorageError
from ..storage.supabase_data import StorageUnavailable, SupabaseDocuments, SupabaseRest, is_uuid, retry_on_conflict
from ..vision.photo import NOT_A_PHOTO, open_photo

PLATFORM_VERSION = "Beta v0"
ENGINE_NAME = "Boletáculo®"
ENGINE_VERSION = "v0.4"
DEFAULT_PLAN = "Beta · Recolector+"

VALID_ZONES = (
    "guadarrama_lozoya",
    "alto_guadarrama",
    "sierra_rincon",
    "sierra_oeste",
    "soria_pinar_grande",
    "soria_urbion",
    "segovia_montes",
    "avila_gredos",
    "cantalojas_galve",
    "burgos_pinares",
    "rioja_cameros",
)
VALID_SPECIES = (
    "edulis",
    "pinophilus",
    "aereus",
    "reticulatus",
    "niscalo",
    "cardo",
)

AVATAR_CATALOG: List[Dict[str, str]] = [
    {
        "id": "avatar_01_explorador",
        "filename": "avatar_01_explorador.png",
        "url": "/static/images/avatars/avatar_01_explorador.png",
        "label": "Explorador de Sierra",
        "tagline": "Brújula, mapa topográfico y pinares de altura",
    },
    {
        "id": "avatar_02_micologo",
        "filename": "avatar_02_micologo.png",
        "url": "/static/images/avatars/avatar_02_micologo.png",
        "label": "Micólogo de Campo",
        "tagline": "Lupa botánica y taxonomía de precisión",
    },
    {
        "id": "avatar_03_montanero",
        "filename": "avatar_03_montanero.png",
        "url": "/static/images/avatars/avatar_03_montanero.png",
        "label": "Montañero Invernal",
        "tagline": "Cumbres frescas, niebla y cotas altas",
    },
    {
        "id": "avatar_04_fotografo",
        "filename": "avatar_04_fotografo.png",
        "url": "/static/images/avatars/avatar_04_fotografo.png",
        "label": "Fotógrafo Naturalista",
        "tagline": "Luz rasante de otoño en el sotobosque",
    },
    {
        "id": "avatar_05_chef",
        "filename": "avatar_05_chef.png",
        "url": "/static/images/avatars/avatar_05_chef.png",
        "label": "Chef Micológico",
        "tagline": "Cocina de temporada y respeto al producto",
    },
    {
        "id": "avatar_06_botanico",
        "filename": "avatar_06_botanico.png",
        "url": "/static/images/avatars/avatar_06_botanico.png",
        "label": "Botánico del Bosque",
        "tagline": "Robles, hayas, pinos y simbiosis micorrícica",
    },
    {
        "id": "avatar_07_guardabosques",
        "filename": "avatar_07_guardabosques.png",
        "url": "/static/images/avatars/avatar_07_guardabosques.png",
        "label": "Guardabosques",
        "tagline": "Custodia forestal y recolección sostenible",
    },
    {
        "id": "avatar_08_meteorologo",
        "filename": "avatar_08_meteorologo.png",
        "url": "/static/images/avatars/avatar_08_meteorologo.png",
        "label": "Meteorólogo de Montaña",
        "tagline": "Lluvias acumuladas, humedad y choque térmico",
    },
    {
        "id": "avatar_09_cartografo",
        "filename": "avatar_09_cartografo.png",
        "url": "/static/images/avatars/avatar_09_cartografo.png",
        "label": "Cartógrafo 3D",
        "tagline": "Curvas de nivel, TWI y relieve digital",
    },
    {
        "id": "avatar_10_artesano",
        "filename": "avatar_10_artesano.png",
        "url": "/static/images/avatars/avatar_10_artesano.png",
        "label": "Cestero Tradicional",
        "tagline": "Cesta de mimbre, navaja limpia y paso ligero",
    },
]

AVATAR_BY_ID: Dict[str, Dict[str, str]] = {item["id"]: item for item in AVATAR_CATALOG}
DEFAULT_AVATAR_ID = AVATAR_CATALOG[0]["id"]


def without_hidden_data(image_bytes: bytes) -> bytes:
    """The same photo without what phones hide inside it: above all, the coordinates where it was taken.

    PNG and WebP keep their format. The rest become a plain JPEG, also the files with several photos of some phones.
    """
    with open_photo(image_bytes) as img:
        fmt = img.format if img.format in ("PNG", "WEBP") else "JPEG"
        try:
            transposed = ImageOps.exif_transpose(img)  # the rotation also lived in the hidden data
            upright = (
                transposed.convert("RGB")
                if fmt == "JPEG" and transposed.mode not in ("L", "RGB", "CMYK")
                else transposed
            )
            clean = Image.new(upright.mode, upright.size)
            clean.paste(upright)
            if upright.mode == "P" and upright.getpalette():
                clean.putpalette(upright.getpalette())
            out = io.BytesIO()
            clean.save(out, format=fmt, **({} if fmt == "PNG" else {"quality": 92}))
        except (OSError, ValueError, SyntaxError):
            raise ValueError(NOT_A_PHOTO) from None
    return out.getvalue()


def _photo_kind(clean: bytes) -> Tuple[str, str]:
    """(extension, type) of what `without_hidden_data` returns, whatever the file was called."""
    if clean.startswith(b"\x89PNG"):
        return "png", "image/png"
    return ("webp", "image/webp") if clean.startswith(b"RIFF") else ("jpg", "image/jpeg")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _demo_permits(now: str) -> List[Dict[str, Any]]:
    return [
        {
            "id": "demo-rascafria",
            "coto_name": "Coto Micológico de Rascafría – Valle del Lozoya",
            "municipality": "Rascafría (Madrid)",
            "holder_name": "Explorador Beta",
            "code": "CM-LOZ-2026-0418",
            "valid_from": "2026-10-01",
            "valid_to": "2026-12-31",
            "daily_quota_kg": 5.0,
            "notes": "Permiso de demostración para recolección recreativa responsable",
            "is_demo": True,
            "created_at": now,
        },
        {
            "id": "demo-micocyl",
            "coto_name": "Micocyl · Sierra de Guadarrama",
            "municipality": "El Espinar / Navafría",
            "holder_name": "Explorador Beta",
            "code": "MICOCYL-2026-8821",
            "valid_from": "2026-10-01",
            "valid_to": "2026-12-31",
            "daily_quota_kg": 5.0,
            "notes": "Certificado digital de muestra para cotos regulados",
            "is_demo": True,
            "created_at": now,
        },
    ]


def _infer_name_from_email(email: str) -> str:
    local = email.split("@", 1)[0].strip()
    parts = [p for p in local.replace(".", " ").replace("_", " ").replace("-", " ").split() if p]
    if not parts:
        return "Explorador Beta"
    return " ".join(p.capitalize() for p in parts[:3])


def build_private_model_summary(findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute private Bayesian personal layer stats from the user's local findings."""
    items = list(findings or [])
    total_pins = len(items)
    found_count = sum(1 for item in items if item.get("found") and not item.get("spot"))
    empty_count = sum(1 for item in items if not item.get("found"))

    species_counts: Dict[str, int] = {sp: 0 for sp in VALID_SPECIES}
    for item in items:
        sp = str(item.get("species") or "edulis")
        species_counts[sp] = species_counts.get(sp, 0) + 1

    pin_word = "chincheta" if total_pins == 1 else "chinchetas"
    model_version = f"{ENGINE_NAME} {ENGINE_VERSION} + capa privada ({total_pins} {pin_word})"

    if total_pins == 0:
        calibration_status = "Base (sin chinchetas privadas)"
    elif total_pins < 3:
        calibration_status = "Calibrando con tus hallazgos"
    else:
        calibration_status = "Modelo privado activo"

    return {
        "base_engine": f"{ENGINE_NAME} {ENGINE_VERSION}",
        "model_version": model_version,
        "calibration_status": calibration_status,
        "privacy_mode": "Aislado en tu cuenta · Zero-leak",
        "total_pins": total_pins,
        "found_count": found_count,
        "empty_count": empty_count,
        "species_counts": species_counts,
        "radius_m": 180,
        "active_niche_days": 12,
        "recent_pins": items[:12],
    }


class AccountStore:
    """Lightweight persistent JSON store for the local Boletaria Studio account."""

    def __init__(
        self,
        account_path: Optional[Path] = None,
        reports_dir: Optional[Path] = None,
        images_dir: Optional[Path] = None,
        permit_docs_dir: Optional[Path] = None,
        *,
        user_id: Optional[str] = None,
        documents: Optional[SupabaseDocuments] = None,
        media: Optional[MediaStorage] = None,
        contacts: Optional[SupabaseRest] = None,
    ):
        """Local files by default. With `documents` (and a `user_id`), everything lives in Supabase instead."""
        if documents is not None and (media is None or not is_uuid(user_id)):
            raise ValueError("Guardar una cuenta en Supabase exige un usuario suyo y un almacén de archivos.")
        self.user_id = user_id
        self._documents = documents
        self._media = media
        self._contacts = contacts
        self._versions = threading.local()
        self.account_path = Path(account_path) if account_path is not None else (DATA_DIR / "user_account.json")
        self.account_path.parent.mkdir(parents=True, exist_ok=True)
        self.reports_dir = Path(reports_dir) if reports_dir is not None else (self.account_path.parent / "user_reports")
        self.images_dir = Path(images_dir) if images_dir is not None else (self.account_path.parent / "vision_images")
        self.permit_docs_dir = (
            Path(permit_docs_dir) if permit_docs_dir is not None else (self.account_path.parent / "permit_documents")
        )
        self.contacts_path = self.account_path.parent / "contact_messages.json"
        if self._documents is None and not self.account_path.exists():
            self._write_raw(self._default_state())

    @staticmethod
    def document_key(user_id: str) -> str:
        return f"account:{user_id}"

    # ------------------------------------------------------------------ files (photos, permits, PDFs)
    def _media_key(self, folder: Path, name: str) -> str:
        return f"{self.user_id}/{folder.name}/{name}"

    def _save_file(self, folder: Path, name: str, content: bytes, mime: str) -> None:
        if self._documents is not None:
            self._media.put_bytes(self._media_key(folder, name), content, content_type=mime)
            return
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)

    def _load_file(self, folder: Path, name: str) -> Optional[bytes]:
        if self._documents is not None:
            return self._media.get_bytes(self._media_key(folder, name))
        path = folder / name
        return path.read_bytes() if path.exists() else None

    def _remove_file(self, folder: Path, name: str) -> None:
        """Best effort: the account no longer points to the file, so a leftover is never shown."""
        try:
            if self._documents is not None:
                self._media.delete(self._media_key(folder, name))
            else:
                (folder / name).unlink()
        except (OSError, MediaStorageError):
            pass

    @staticmethod
    def _default_state() -> Dict[str, Any]:
        now = _utc_now_iso()
        return {
            "signed_in": False,
            "name": "",
            "email": "",
            "avatar_id": DEFAULT_AVATAR_ID,
            "favorite_zone": VALID_ZONES[0],
            "favorite_species": VALID_SPECIES[0],
            "plan": DEFAULT_PLAN,
            "recolector_waitlist": False,
            "permits": _demo_permits(now),
            "custom_zones": [],
            "reports": [],
            "harvests": [],
            "vision_images": [],
            "created_at": now,
            "updated_at": now,
        }

    def _read_raw(self) -> Dict[str, Any]:
        default = self._default_state()
        if self._documents is not None:
            # A failure raises: returning the default here would let the next write erase the real account
            data, self._versions.current = self._documents.get(self.document_key(self.user_id))
            if data is None:
                return default
        else:
            if not self.account_path.exists():
                return default
            try:
                data = json.loads(self.account_path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    return default
            except (OSError, ValueError):
                return default

        merged = dict(default)
        merged.update(data)
        if "permits" not in data:
            merged["permits"] = _demo_permits(str(merged.get("created_at") or _utc_now_iso()))
        elif not isinstance(data.get("permits"), list):
            merged["permits"] = []
        else:
            merged["permits"] = [dict(p) for p in data["permits"] if isinstance(p, dict)]
        if not isinstance(merged.get("reports"), list):
            merged["reports"] = []
        else:
            merged["reports"] = [dict(r) for r in merged["reports"] if isinstance(r, dict)]
        if not isinstance(merged.get("harvests"), list):
            merged["harvests"] = []
        else:
            merged["harvests"] = [dict(h) for h in merged["harvests"] if isinstance(h, dict)]
        if not isinstance(merged.get("vision_images"), list):
            merged["vision_images"] = []
        else:
            merged["vision_images"] = [dict(im) for im in merged["vision_images"] if isinstance(im, dict)]
        if not isinstance(merged.get("custom_zones"), list):
            merged["custom_zones"] = []
        else:
            merged["custom_zones"] = [dict(cz) for cz in merged["custom_zones"] if isinstance(cz, dict) and cz.get("id")]
        custom_zone_ids = {str(cz.get("id")) for cz in merged["custom_zones"]}
        merged["recolector_waitlist"] = bool(merged.get("recolector_waitlist", False))
        if merged.get("avatar_id") not in AVATAR_BY_ID:
            merged["avatar_id"] = DEFAULT_AVATAR_ID
        if merged.get("favorite_zone") not in VALID_ZONES and merged.get("favorite_zone") not in custom_zone_ids:
            merged["favorite_zone"] = VALID_ZONES[0]
        if merged.get("favorite_species") not in VALID_SPECIES:
            merged["favorite_species"] = VALID_SPECIES[0]
        if not merged.get("plan"):
            merged["plan"] = DEFAULT_PLAN
        merged["signed_in"] = bool(merged.get("signed_in", False))
        return merged

    def _write_raw(self, data: Dict[str, Any]) -> None:
        if self._documents is not None:
            self._versions.current = self._documents.put(
                self.document_key(self.user_id), data, version=self._versions.current, user_id=self.user_id,
            )
            return
        self.account_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.account_path.with_name(
            f"{self.account_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
        )
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(self.account_path)

    @staticmethod
    def _enrich(raw: Dict[str, Any]) -> Dict[str, Any]:
        avatar = AVATAR_BY_ID.get(raw.get("avatar_id", DEFAULT_AVATAR_ID), AVATAR_CATALOG[0])
        out = dict(raw)
        out["avatar_id"] = avatar["id"]
        out["avatar_url"] = avatar["url"]
        out["avatar_label"] = avatar["label"]
        return out

    @staticmethod
    def _validate_avatar_id(avatar_id: Optional[str]) -> Optional[str]:
        if avatar_id is None or avatar_id == "":
            return None
        clean = str(avatar_id).strip()
        if clean not in AVATAR_BY_ID:
            raise ValueError(f"Unknown avatar_id '{clean}'.")
        return clean

    @staticmethod
    def _validate_email(email: Optional[str]) -> str:
        clean = str(email or "").strip().lower()
        if not clean or "@" not in clean or "." not in clean.split("@", 1)[-1]:
            raise ValueError("Introduce un correo electrónico válido.")
        return clean

    def get_user(self) -> Dict[str, Any]:
        return self._enrich(self._read_raw())

    @retry_on_conflict
    def login(
        self,
        email: str,
        name: Optional[str] = None,
        avatar_id: Optional[str] = None,
        *,
        preserve_email: bool = False,
    ) -> Dict[str, Any]:
        clean_email = self._validate_email(email)
        clean_avatar = self._validate_avatar_id(avatar_id)
        data = self._read_raw()

        existing_email = str(data.get("email") or "").strip().lower()
        effective_email = existing_email if (preserve_email and existing_email) else clean_email

        clean_name = str(name or "").strip()
        if clean_name:
            data["name"] = clean_name
        elif not data.get("name") or data.get("email") != effective_email:
            data["name"] = _infer_name_from_email(effective_email)

        data["email"] = effective_email
        if clean_avatar:
            data["avatar_id"] = clean_avatar
        data["signed_in"] = True
        data["plan"] = data.get("plan") or DEFAULT_PLAN
        if not data.get("created_at"):
            data["created_at"] = _utc_now_iso()
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return self._enrich(data)

    @retry_on_conflict
    def register(
        self,
        name: str,
        email: str,
        avatar_id: Optional[str] = None,
        favorite_zone: Optional[str] = None,
        favorite_species: Optional[str] = None,
        *,
        preserve_plan: bool = False,
        preserve_email: bool = False,
    ) -> Dict[str, Any]:
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValueError("Introduce tu nombre o alias para crear tu cuenta Beta.")
        clean_email = self._validate_email(email)
        clean_avatar = self._validate_avatar_id(avatar_id)

        data = self._read_raw()
        data["name"] = clean_name
        existing_email = str(data.get("email") or "").strip().lower()
        if not (preserve_email and existing_email):
            data["email"] = clean_email
        if clean_avatar:
            data["avatar_id"] = clean_avatar
        if favorite_zone in VALID_ZONES:
            data["favorite_zone"] = favorite_zone
        if favorite_species in VALID_SPECIES:
            data["favorite_species"] = favorite_species
        if preserve_plan:
            data["plan"] = data.get("plan") or DEFAULT_PLAN
        else:
            data["plan"] = DEFAULT_PLAN
        data["signed_in"] = True
        data["created_at"] = data.get("created_at") or _utc_now_iso()
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return self._enrich(data)

    @retry_on_conflict
    def confirm_adult(self) -> None:
        """Keep the day on which the owner said to be 18 or older: the only proof there is of having asked."""
        data = self._read_raw()
        if not data.get("adult_confirmed_at"):
            data["adult_confirmed_at"] = _utc_now_iso()
            self._write_raw(data)

    @retry_on_conflict
    def update_profile(
        self,
        name: Optional[str] = None,
        email: Optional[str] = None,
        avatar_id: Optional[str] = None,
        favorite_zone: Optional[str] = None,
        favorite_species: Optional[str] = None,
        recolector_waitlist: Optional[bool] = None,
        plan: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_avatar = self._validate_avatar_id(avatar_id)
        data = self._read_raw()

        if recolector_waitlist is not None:
            data["recolector_waitlist"] = bool(recolector_waitlist)
        if plan is not None and str(plan).strip():
            data["plan"] = str(plan).strip()[:80]
        if name is not None:
            clean_name = str(name).strip()
            if clean_name:
                data["name"] = clean_name
        if email is not None and str(email).strip():
            # Email is immutable once registered on the account
            if not str(data.get("email") or "").strip():
                data["email"] = self._validate_email(email)
        if clean_avatar:
            data["avatar_id"] = clean_avatar
        if favorite_zone is not None:
            custom_zone_ids = {str(cz.get("id")) for cz in (data.get("custom_zones") or [])}
            if favorite_zone not in VALID_ZONES and favorite_zone not in custom_zone_ids:
                raise ValueError(f"Unknown favorite_zone '{favorite_zone}'.")
            data["favorite_zone"] = favorite_zone
        if favorite_species is not None:
            if favorite_species not in VALID_SPECIES:
                raise ValueError(f"Unknown favorite_species '{favorite_species}'.")
            data["favorite_species"] = favorite_species

        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return self._enrich(data)

    @retry_on_conflict
    def logout(self) -> Dict[str, Any]:
        data = self._read_raw()
        data["signed_in"] = False
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return self._enrich(data)

    # ------------------------------------------------------------------ permits
    @staticmethod
    def _normalize_permit_doc_meta(filename: str, mime: str) -> Tuple[str, str]:
        raw_name = str(filename or "").strip()
        low_name = raw_name.lower()
        low_mime = str(mime or "").strip().lower()
        if low_name.endswith(".pdf") or low_mime == "application/pdf":
            return ".pdf", "application/pdf"
        if low_name.endswith(".png") or low_mime == "image/png":
            return ".png", "image/png"
        if low_name.endswith(".webp") or low_mime == "image/webp":
            return ".webp", "image/webp"
        if low_name.endswith((".jpg", ".jpeg")) or low_mime in ("image/jpeg", "image/jpg"):
            return ".jpg", "image/jpeg"
        raise ValueError("Formato no soportado. Adjunta un archivo PDF o una imagen (PNG, JPG, WebP).")

    def add_permit(
        self,
        coto_name: str,
        municipality: str = "",
        holder_name: str = "",
        code: str = "",
        valid_from: str = "",
        valid_to: str = "",
        daily_quota_kg: Optional[float] = 5.0,  # None or "": nobody knows it
        notes: str = "",
        document_bytes: Optional[bytes] = None,
        document_filename: str = "",
        document_mime: str = "",
    ) -> Dict[str, Any]:
        clean_coto = str(coto_name or "").strip()
        clean_code = str(code or "").strip()
        has_doc = bool(document_bytes and len(document_bytes) > 0)
        if not clean_coto:
            if has_doc:
                clean_coto = "Licencia micológica adjunta (pendiente OCR)"
            else:
                raise ValueError("Indica el nombre del coto o aprovechamiento.")
        if not clean_code:
            if has_doc:
                clean_code = f"DOC-{datetime.now(timezone.utc).strftime('%Y')}-{uuid4().hex[:4].upper()}"
            else:
                raise ValueError("Indica el código o número del permiso.")
        try:
            quota = float(daily_quota_kg) if daily_quota_kg not in (None, "") else None
        except (TypeError, ValueError):
            raise ValueError("El cupo diario debe ser un número (kg).")
        if quota is not None and quota < 0:
            raise ValueError("El cupo diario no puede ser negativo.")
        if has_doc and document_bytes is not None and len(document_bytes) > 15 * 1024 * 1024:
            raise ValueError("El documento adjunto supera el límite de 15 MB.")

        # Mint ID and upload binary once outside the optimistic-lock retry loop so retries never leak orphan files
        permit_id = f"perm-{uuid4().hex[:8]}"
        uploaded_name: Optional[str] = None
        doc_meta: Dict[str, Any] = {
            "has_document": False,
            "document_url": "",
            "document_mime": "",
            "document_ext": "",
            "document_filename": "",
            "ocr_status": "",
        }
        if has_doc and document_bytes is not None:
            ext, clean_mime = self._normalize_permit_doc_meta(document_filename, document_mime)
            if clean_mime.startswith("image/"):
                document_bytes = without_hidden_data(document_bytes)
                kind, clean_mime = _photo_kind(document_bytes)
                ext = f".{kind}"
            uploaded_name = f"{permit_id}{ext}"
            self._save_file(self.permit_docs_dir, uploaded_name, document_bytes, clean_mime)
            doc_meta = {
                "has_document": True,
                "document_url": f"/api/account/permits/{permit_id}/document",
                "document_mime": clean_mime,
                "document_ext": ext,
                "document_filename": Path(str(document_filename or uploaded_name)).name,
                "document_at": _utc_now_iso(),
                "ocr_status": "pending_ocr",
            }

        permit = {
            "id": permit_id,
            "coto_name": clean_coto,
            "municipality": str(municipality or "").strip(),
            "holder_name": str(holder_name or "").strip(),
            "code": clean_code,
            "valid_from": str(valid_from or "").strip()[:10],
            "valid_to": str(valid_to or "").strip()[:10],
            "daily_quota_kg": None if quota is None else round(quota, 2),
            "notes": str(notes or "").strip(),
            "is_demo": False,
            "created_at": _utc_now_iso(),
            **doc_meta,
        }

        @retry_on_conflict
        def _commit() -> Dict[str, Any]:
            data = self._read_raw()
            data["permits"].insert(0, dict(permit))
            data["updated_at"] = _utc_now_iso()
            self._write_raw(data)
            return dict(permit)

        try:
            return _commit()
        except Exception:
            if uploaded_name is not None:
                try:
                    self._remove_file(self.permit_docs_dir, uploaded_name)
                except Exception:
                    pass
            raise

    def attach_permit_document(
        self,
        permit_id: str,
        document_bytes: bytes,
        document_filename: str = "",
        document_mime: str = "",
    ) -> Optional[Dict[str, Any]]:
        pid = str(permit_id or "")
        if not pid or "/" in pid or "\\" in pid or ".." in pid:
            return None
        if not document_bytes:
            raise ValueError("Adjunta un archivo PDF o imagen válido.")
        if len(document_bytes) > 15 * 1024 * 1024:
            raise ValueError("El documento adjunto supera el límite de 15 MB.")
        ext, clean_mime = self._normalize_permit_doc_meta(document_filename, document_mime)
        if clean_mime.startswith("image/"):
            document_bytes = without_hidden_data(document_bytes)
            kind, clean_mime = _photo_kind(document_bytes)
            ext = f".{kind}"
        uploaded_once = False

        @retry_on_conflict
        def _commit() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
            nonlocal uploaded_once
            data = self._read_raw()
            target = None
            for p in data["permits"]:
                if str(p.get("id")) == pid:
                    target = p
                    break
            if target is None:
                return None, None
            old_ext = str(target.get("document_ext") or "")
            if not uploaded_once:
                self._save_file(self.permit_docs_dir, f"{pid}{ext}", document_bytes, clean_mime)
                uploaded_once = True
            target["has_document"] = True
            target["document_url"] = f"/api/account/permits/{pid}/document"
            target["document_mime"] = clean_mime
            target["document_ext"] = ext
            target["document_filename"] = Path(str(document_filename or f"{pid}{ext}")).name
            target["document_at"] = _utc_now_iso()  # tells the phone that its copy is old
            target["ocr_status"] = "pending_ocr"
            data["updated_at"] = _utc_now_iso()
            self._write_raw(data)
            stale = f"{pid}{old_ext}" if (old_ext and old_ext != ext) else None
            return dict(target), stale

        result, stale_name = _commit()
        if stale_name:
            try:
                self._remove_file(self.permit_docs_dir, stale_name)
            except Exception:
                pass
        return result

    def get_permit_document(self, permit_id: str) -> Optional[Tuple[Dict[str, Any], bytes]]:
        pid = str(permit_id or "")
        if not pid or "/" in pid or "\\" in pid or ".." in pid:
            return None
        for p in self._read_raw()["permits"]:
            if str(p.get("id")) == pid:
                ext = str(p.get("document_ext") or "")
                if not ext:
                    return None
                content = self._load_file(self.permit_docs_dir, f"{pid}{ext}")
                return (dict(p), content) if content is not None else None
        return None

    @retry_on_conflict
    def delete_permit(self, permit_id: str) -> bool:
        pid = str(permit_id or "")
        data = self._read_raw()
        removed = [p for p in data["permits"] if str(p.get("id")) == pid]
        kept = [p for p in data["permits"] if str(p.get("id")) != pid]
        if len(kept) == len(data["permits"]):
            return False
        data["permits"] = kept
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        if pid and "/" not in pid and "\\" not in pid and ".." not in pid:
            for item in removed:
                ext = str(item.get("document_ext") or "")
                if ext:
                    self._remove_file(self.permit_docs_dir, f"{pid}{ext}")
        return True

    # ------------------------------------------------------------------ reports
    @staticmethod
    def _summarize_audit(audit_data: Dict[str, Any]) -> Dict[str, Any]:
        summary = audit_data.get("summary") or {}
        points = audit_data.get("points") or []
        avg = summary.get("mean_autumn_150m_pct")
        if avg is None:
            avg = summary.get("mean_current_pct", 0.0)
        avg = float(avg or 0.0)
        if summary.get("n_in_bounds", 0) == 0:
            verdict = "FUERA"
        elif avg >= 65.0:
            verdict = "ALTA"
        elif avg >= 35.0:
            verdict = "MEDIA"
        else:
            verdict = "BAJA"
        zones: List[str] = []
        for z in audit_data.get("zones_meta") or []:
            name = z.get("zone_name") or z.get("short_zone") if isinstance(z, dict) else None
            if name and name not in zones:
                zones.append(str(name))
        if not zones:
            for pt in points:
                name = pt.get("zone_name")
                if name and name not in zones:
                    zones.append(str(name))
        return {
            "species": audit_data.get("species", ""),
            "species_name": audit_data.get("species_name", ""),
            "points_count": int(summary.get("n_total", len(points))),
            "avg_score_pct": round(avg, 1),
            "verdict": verdict,
            "zones": zones,
        }

    def save_report(self, audit_data: Dict[str, Any], pdf_bytes: bytes) -> Dict[str, Any]:
        report_id = f"rep-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}"
        filename = f"{report_id}.pdf"
        self._save_file(self.reports_dir, filename, pdf_bytes, "application/pdf")
        meta = {
            "id": report_id,
            "filename": f"Boletaria_Auditoria_Setales_{report_id}.pdf",
            "created_at": _utc_now_iso(),
            **self._summarize_audit(audit_data or {}),
        }

        @retry_on_conflict
        def _commit() -> List[str]:
            data = self._read_raw()
            reports = [dict(meta)] + data["reports"]
            pruned = [f"{old.get('id')}.pdf" for old in reports[50:] if old.get("id")]
            data["reports"] = reports[:50]
            data["updated_at"] = _utc_now_iso()
            self._write_raw(data)
            return pruned

        try:
            pruned_names = _commit()
        except Exception:
            try:
                self._remove_file(self.reports_dir, filename)
            except Exception:
                pass
            raise
        for old_name in pruned_names:
            try:
                self._remove_file(self.reports_dir, old_name)
            except Exception:
                pass
        return dict(meta)

    def get_report_pdf(self, report_id: str) -> Optional[Tuple[Dict[str, Any], bytes]]:
        rid = str(report_id or "")
        if not rid or "/" in rid or "\\" in rid or ".." in rid:
            return None
        for meta in self._read_raw()["reports"]:
            if str(meta.get("id")) == rid:
                content = self._load_file(self.reports_dir, f"{rid}.pdf")
                return (dict(meta), content) if content is not None else None
        return None

    @retry_on_conflict
    def delete_report(self, report_id: str) -> bool:
        rid = str(report_id or "")
        data = self._read_raw()
        kept = [r for r in data["reports"] if str(r.get("id")) != rid]
        if len(kept) == len(data["reports"]):
            return False
        data["reports"] = kept
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        if rid and "/" not in rid and "\\" not in rid and ".." not in rid:
            self._remove_file(self.reports_dir, f"{rid}.pdf")
        return True

    # ------------------------------------------------------------------ harvests
    @retry_on_conflict
    def add_harvest(
        self,
        harvest_date: str,
        species: str,
        kg: float,
        zone: Optional[str] = None,
        notes: str = "",
        lon: Optional[float] = None,
        lat: Optional[float] = None,
        location_label: str = "",
        finding_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        clean_date = str(harvest_date or "").strip()[:10]
        try:
            date.fromisoformat(clean_date)
        except ValueError:
            raise ValueError("Introduce una fecha válida (YYYY-MM-DD).")
        clean_sp = str(species or "edulis").strip()
        if clean_sp not in VALID_SPECIES:
            raise ValueError(f"Unknown species '{clean_sp}'.")
        try:
            clean_kg = float(kg)
        except (TypeError, ValueError):
            raise ValueError("Indica una cantidad válida en kilogramos.")
        if not 0.0 < clean_kg <= 50.0:  # written so that NaN does not get through
            raise ValueError("Los kilos recolectados deben estar entre 0,1 y 50,0 kg.")

        clean_lon: Optional[float] = None
        clean_lat: Optional[float] = None
        if lon is not None and lat is not None:
            try:
                f_lon = float(lon)
                f_lat = float(lat)
            except (TypeError, ValueError):
                raise ValueError("Coordenadas de ubicación inválidas.")
            if not (-180.0 <= f_lon <= 180.0 and -90.0 <= f_lat <= 90.0):
                raise ValueError("Coordenadas de ubicación fuera de rango.")
            clean_lon = round(f_lon, 5)
            clean_lat = round(f_lat, 5)

        data = self._read_raw()
        clean_zone = str(zone or data.get("favorite_zone") or VALID_ZONES[0]).strip()
        if clean_zone not in VALID_ZONES:
            clean_zone = VALID_ZONES[0]

        existing_ids = {str(h.get("id")) for h in data["harvests"]}
        harv_id = f"harv-{uuid4().hex[:8]}"
        while harv_id in existing_ids:
            harv_id = f"harv-{uuid4().hex[:8]}"

        rec = {
            "id": harv_id,
            "date": clean_date,
            "zone": clean_zone,
            "species": clean_sp,
            "kg": round(clean_kg, 2),
            "notes": str(notes or "").strip(),
            "lon": clean_lon,
            "lat": clean_lat,
            "location_label": str(location_label or "").strip(),
            "finding_id": int(finding_id) if finding_id is not None else None,
            "created_at": _utc_now_iso(),
        }
        harvests = [rec] + list(data["harvests"])
        harvests.sort(key=lambda item: (str(item.get("date", "")), str(item.get("created_at", ""))), reverse=True)
        data["harvests"] = harvests[:200]
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return dict(rec)

    @retry_on_conflict
    def delete_harvest(self, harvest_id: str) -> bool:
        data = self._read_raw()
        kept = [h for h in data["harvests"] if str(h.get("id")) != str(harvest_id)]
        if len(kept) == len(data["harvests"]):
            return False
        data["harvests"] = kept
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return True

    @retry_on_conflict
    def link_harvest(self, harvest_id: str, finding_id: int) -> None:
        """Remember which spot of the map was created by this diary entry."""
        data = self._read_raw()
        for h in data["harvests"]:
            if str(h.get("id")) == str(harvest_id):
                h.update(finding_id=int(finding_id), made_pin=True)
                self._write_raw(data)

    @retry_on_conflict
    def unlink_finding(self, finding_id: int) -> None:
        """A deleted spot leaves its kilos in the diary, but not the place."""
        data = self._read_raw()
        linked = [h for h in data["harvests"] if h.get("finding_id") == int(finding_id)]
        for h in linked:
            h.update(finding_id=None, lon=None, lat=None)
        if linked:
            data["updated_at"] = _utc_now_iso()
            self._write_raw(data)

    # ------------------------------------------------------------------ vision images (training pool)
    def save_vision_image(
        self,
        image_bytes: bytes,
        filename: str,
        result: Dict[str, Any],
        *,
        zone: str = "",
        species_context: str = "",
        target_date: str = "",
    ) -> Dict[str, Any]:
        """Keep the photo and its result in the user's gallery."""
        if not image_bytes:
            raise ValueError("La imagen está vacía.")
        image_bytes = without_hidden_data(image_bytes)
        ext, mime = _photo_kind(image_bytes)
        img_id = f"img-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}"
        stored_name = f"{img_id}.{ext}"
        self._save_file(self.images_dir, stored_name, image_bytes, mime)

        backend = str(result.get("vision_backend") or "")
        model_name = str(result.get("model_name") or "Boletáculo Vision")
        model_version = str(result.get("model_version") or "")

        top_cands = []
        for cand in (result.get("top_candidates") or [])[:3]:
            if isinstance(cand, dict):
                top_cands.append({
                    "scientific_name": str(cand.get("scientific_name") or ""),
                    "common_name": str(cand.get("common_name") or ""),
                    "confidence_pct": round(float(cand.get("confidence_pct") or 0.0), 1),
                    "category": str(cand.get("category") or ""),
                    "is_dangerous": bool(cand.get("is_dangerous", False)),
                })

        meta = {
            "id": img_id,
            "filename": Path(str(filename or stored_name)).name[:120],
            "ext": ext,
            "mime": mime,
            "image_url": f"/api/account/images/{img_id}/file",
            "uploaded_at": _utc_now_iso(),
            "zone": str(zone or ""),
            "species_context": str(species_context or ""),
            "target_date": str(target_date or "")[:10],
            "model_name": model_name,
            "model_version": model_version,
            "vision_backend": backend,
            "reliability_pct": round(float(result.get("reliability_pct") or (top_cands[0]["confidence_pct"] if top_cands else 0.0)), 1),
            "top_candidates": top_cands,
            "expert_summary": str(result.get("expert_summary") or ""),
            "safety_alert": bool(result.get("safety_alert", False)),
            "abstained": bool(result.get("abstained", False)),
            "warning": str(result.get("warning") or ""),
            "training_pool": False,  # nobody has been asked: only an explicit yes could turn it on
        }

        @retry_on_conflict
        def _commit() -> List[str]:
            data = self._read_raw()
            imgs = [dict(meta)] + list(data.get("vision_images") or [])
            pruned: List[str] = []
            for old in imgs[200:]:
                old_id = str(old.get("id") or "")
                old_ext = str(old.get("ext") or "jpg")
                if old_id and "/" not in old_id and ".." not in old_id:
                    pruned.append(f"{old_id}.{old_ext}")
            data["vision_images"] = imgs[:200]
            data["updated_at"] = _utc_now_iso()
            self._write_raw(data)
            return pruned

        try:
            pruned_names = _commit()
        except Exception:
            try:
                self._remove_file(self.images_dir, stored_name)
            except Exception:
                pass
            raise
        for old_name in pruned_names:
            try:
                self._remove_file(self.images_dir, old_name)
            except Exception:
                pass
        return dict(meta)

    def get_vision_image_file(self, image_id: str) -> Optional[Tuple[Dict[str, Any], bytes]]:
        iid = str(image_id or "")
        if not iid or "/" in iid or "\\" in iid or ".." in iid:
            return None
        for meta in self._read_raw().get("vision_images") or []:
            if str(meta.get("id")) == iid:
                ext = str(meta.get("ext") or "jpg")
                content = self._load_file(self.images_dir, f"{iid}.{ext}")
                return (dict(meta), content) if content is not None else None
        return None

    @retry_on_conflict
    def delete_vision_image(self, image_id: str) -> bool:
        iid = str(image_id or "")
        data = self._read_raw()
        target = None
        kept = []
        for im in data.get("vision_images") or []:
            if str(im.get("id")) == iid:
                target = im
            else:
                kept.append(im)
        if target is None:
            return False
        data["vision_images"] = kept
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        if iid and "/" not in iid and "\\" not in iid and ".." not in iid:
            ext = str(target.get("ext") or "jpg")
            self._remove_file(self.images_dir, f"{iid}.{ext}")
        return True

    # ------------------------------------------------------------------ custom favorite zones
    def list_custom_zones(self) -> List[Dict[str, Any]]:
        return list(self._read_raw().get("custom_zones") or [])

    def get_custom_zone(self, zone_id: str) -> Optional[Dict[str, Any]]:
        zid = str(zone_id or "").strip()
        if not zid:
            return None
        for cz in self._read_raw().get("custom_zones") or []:
            if str(cz.get("id")) == zid:
                return dict(cz)
        return None

    @retry_on_conflict
    def add_custom_zone(
        self,
        name: str,
        center_lon: float,
        center_lat: float,
        radius_km: float = 1.5,
        base_zone_id: Optional[str] = None,
        set_favorite: bool = False,
        shape: Optional[str] = None,
        polygon: Optional[List[List[float]]] = None,
    ) -> Dict[str, Any]:
        clean_name = str(name or "").strip()[:80]
        if not clean_name:
            raise ValueError("Introduce un nombre para tu zona favorita.")
        try:
            f_lon = float(center_lon)
            f_lat = float(center_lat)
            f_rad = float(radius_km)
        except (TypeError, ValueError):
            raise ValueError("Coordenadas o radio de zona inválidos.")
        if not (-180.0 <= f_lon <= 180.0 and -90.0 <= f_lat <= 90.0):
            raise ValueError("Coordenadas de centro fuera de rango.")
        if not (0.05 <= f_rad <= 12.0):
            raise ValueError("El radio debe estar entre 50 m y 12 km.")

        clean_polygon: Optional[List[List[float]]] = None
        if isinstance(polygon, list) and len(polygon) >= 3:
            pts: List[List[float]] = []
            for pt in polygon[:80]:
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    try:
                        plon = round(float(pt[0]), 5)
                        plat = round(float(pt[1]), 5)
                        if -180.0 <= plon <= 180.0 and -90.0 <= plat <= 90.0:
                            pts.append([plon, plat])
                    except (TypeError, ValueError):
                        continue
            if len(pts) >= 3:
                if pts[0] != pts[-1]:
                    pts.append(list(pts[0]))
                clean_polygon = pts

        clean_shape = "polygon" if (clean_polygon and shape != "circle") else "circle"

        clean_base = str(base_zone_id or VALID_ZONES[0]).strip()
        if clean_base not in VALID_ZONES:
            clean_base = VALID_ZONES[0]

        data = self._read_raw()
        existing = list(data.get("custom_zones") or [])
        existing_ids = {str(z.get("id")) for z in existing}
        zone_id = f"cz-{uuid4().hex[:8]}"
        while zone_id in existing_ids:
            zone_id = f"cz-{uuid4().hex[:8]}"

        rec: Dict[str, Any] = {
            "id": zone_id,
            "name": clean_name,
            "base_zone_id": clean_base,
            "center_lon": round(f_lon, 5),
            "center_lat": round(f_lat, 5),
            "radius_km": round(f_rad, 3),
            "shape": clean_shape,
            "created_at": _utc_now_iso(),
        }
        if clean_shape == "polygon" and clean_polygon:
            rec["polygon"] = clean_polygon
        data["custom_zones"] = ([rec] + existing)[:25]
        if set_favorite:
            data["favorite_zone"] = zone_id
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return dict(rec)

    @retry_on_conflict
    def delete_custom_zone(self, zone_id: str) -> bool:
        zid = str(zone_id or "").strip()
        data = self._read_raw()
        zones = list(data.get("custom_zones") or [])
        removed = next((z for z in zones if str(z.get("id")) == zid), None)
        if removed is None:
            return False
        data["custom_zones"] = [z for z in zones if str(z.get("id")) != zid]
        if data.get("favorite_zone") == zid:
            fallback = str(removed.get("base_zone_id") or VALID_ZONES[0])
            data["favorite_zone"] = fallback if fallback in VALID_ZONES else VALID_ZONES[0]
        data["updated_at"] = _utc_now_iso()
        self._write_raw(data)
        return True

    # ------------------------------------------------------------------ contact & coto error reports
    def save_contact_message(
        self,
        *,
        name: str,
        email: str,
        topic: str,
        subject: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_email = self._validate_email(email)
        clean_msg = str(message or "").strip()
        if len(clean_msg) < 5:
            raise ValueError("Escribe un mensaje un poco más detallado (mínimo 5 caracteres).")
        effective_uid = (
            str(user_id).strip()
            if user_id
            else (str(self.user_id).strip() if self.user_id else None)
        )
        ticket_id = f"cnt-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}"
        record = {
            "id": ticket_id,
            "created_at": _utc_now_iso(),
            "user_id": effective_uid,
            "name": str(name or "").strip()[:120],
            "email": clean_email,
            "topic": str(topic or "general").strip()[:60],
            "subject": str(subject or "Consulta Boletaria").strip()[:180],
            "message": clean_msg[:4000],
            "metadata": dict(metadata or {}),
        }
        if self._contacts is not None:
            self._contacts.request(
                "POST", "contact_messages", prefer="return=minimal",
                body={
                    **{k: record[k] for k in ("name", "email", "topic", "subject", "message", "created_at")},
                    "user_id": effective_uid if is_uuid(effective_uid) else None,
                    "metadata_json": {**record["metadata"], "ticket_id": ticket_id},
                },
            )
            return record
        existing: List[Dict[str, Any]] = []
        if self.contacts_path.exists():
            try:
                loaded = json.loads(self.contacts_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    existing = loaded
            except (OSError, ValueError):
                existing = []
        existing.insert(0, record)
        tmp = self.contacts_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(existing[:500], ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.contacts_path)
        return record

    def build_payload(self, findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        user = self.get_user()
        return {
            "platform_version": PLATFORM_VERSION,
            "engine_name": ENGINE_NAME,
            "engine_version": ENGINE_VERSION,
            "user": user,
            "avatars": [dict(a) for a in AVATAR_CATALOG],
            "private_model": build_private_model_summary(findings),
            "permits": list(user.get("permits") or []),
            "custom_zones": list(user.get("custom_zones") or []),
            "reports": list(user.get("reports") or []),
            "harvests": list(user.get("harvests") or []),
            "vision_images": list(user.get("vision_images") or []),
            "recolector_waitlist": bool(user.get("recolector_waitlist", False)),
        }


_SAFE_UID_RE = re.compile(r"[^A-Za-z0-9_-]+")


class MultiUserAccountManager:
    """Routes each user_id to its own isolated AccountStore on disk.

    ``user_id in (None, "", "default")`` returns ``default_store`` unchanged so
    legacy single-user flows and tests stay 100% backwards-compatible.
    """

    def __init__(
        self,
        default_store: AccountStore,
        users_dir: Optional[Path] = None,
        *,
        documents: Optional[SupabaseDocuments] = None,
        media: Optional[MediaStorage] = None,
    ):
        self.default_store = default_store
        self._documents = documents
        self._media = media
        if users_dir is not None:
            self.users_dir = Path(users_dir)
        else:
            self.users_dir = default_store.account_path.parent / "users"
        self._lock = threading.Lock()
        self._stores: Dict[str, AccountStore] = {}

    @staticmethod
    def safe_user_id(user_id: str) -> str:
        raw = str(user_id or "").strip()
        cleaned = _SAFE_UID_RE.sub("_", raw).strip("._-")[:96]
        if not cleaned or cleaned in (".", "..", "default"):
            cleaned = f"u_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"
        return cleaned

    def user_account_path(self, user_id: str) -> Path:
        safe_id = self.safe_user_id(user_id)
        return self.users_dir / f"{safe_id}.json"

    def user_assets_dir(self, user_id: str) -> Path:
        safe_id = self.safe_user_id(user_id)
        return self.users_dir / safe_id

    def get_store(self, user_id: Optional[str] = None) -> AccountStore:
        uid = str(user_id or "").strip()
        if not uid or uid == "default":
            return self.default_store
        safe_id = self.safe_user_id(uid)
        with self._lock:
            existing = self._stores.get(safe_id)
            if existing is not None:
                return existing
            if self._documents is None:
                self.users_dir.mkdir(parents=True, exist_ok=True)
            elif not is_uuid(uid):
                raise StorageUnavailable("Esta cuenta no es de Supabase: no hay dónde guardar sus datos.")
            assets_dir = self.users_dir / safe_id
            store = AccountStore(
                account_path=self.users_dir / f"{safe_id}.json",
                reports_dir=assets_dir / "user_reports",
                images_dir=assets_dir / "vision_images",
                permit_docs_dir=assets_dir / "permit_documents",
                user_id=uid,
                documents=self._documents,
                media=self._media,
            )
            self._stores[safe_id] = store
            return store

    def delete_user(self, user_id: str) -> bool:
        """Delete an isolated user's JSON account file and associated permits/media."""
        uid = str(user_id or "").strip()
        if not uid or uid == "default":
            return False
        safe_id = self.safe_user_id(uid)
        removed_any = False
        if self._documents is not None and is_uuid(uid):
            removed_any = self._documents.delete(AccountStore.document_key(uid))
            removed_any = self._documents.delete(f"usage:{uid}") or removed_any
            if self._media is not None:
                removed_any = self._media.delete_prefix(uid) > 0 or removed_any
        with self._lock:
            self._stores.pop(safe_id, None)
            acct_file = self.users_dir / f"{safe_id}.json"
            tmp_file = acct_file.with_suffix(".json.tmp")
            assets_dir = self.users_dir / safe_id
            for fp in (acct_file, tmp_file):
                if fp.exists():
                    try:
                        fp.unlink()
                        removed_any = True
                    except OSError:
                        pass
            if assets_dir.exists():
                try:
                    shutil.rmtree(assets_dir)
                    removed_any = True
                except OSError:
                    pass
        return removed_any

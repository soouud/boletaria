"""Anonymous conversion funnel metrics for the permit purchase assistant.

Measures Point 3 of docs/knowledge/institucional/PERMISOS_DESDE_LA_APP.md:
how many users tap "Sacar el permiso" and return with a saved permit.
Stores zero PII (no user ID, email, name, DNI, IP or document data).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re
import threading
from typing import Any, Dict, FrozenSet, Optional, Tuple
from urllib.parse import urlparse

from ..config import DATA_DIR
from ..geo.legal_official import load_legal_refs
from .supabase_data import StorageUnavailable, SupabaseDocuments, retry_on_conflict

METRIC_DOC_KEY = "permit_funnel_metrics"
VALID_STEPS = ("opened", "portal_opened", "saved")
VALID_SURFACES = ("web", "mobile")
MAX_TRACKED_FLOWS = 2000
MAX_DAILY_BUCKETS = 120

OTHER = "Otro"
_FLOW_RE = re.compile(r"^[a-zA-Z0-9_-]{4,48}$")
_HOST_RE = re.compile(r"^[a-z0-9.-]{3,120}$")
_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def _known() -> Tuple[FrozenSet[str], FrozenSet[str]]:
    """Cotos and portals of the legal map. Anybody can call the endpoint: whatever is not here is not written down."""
    refs = [r for r in load_legal_refs().values() if r.get("permit_tokens")]
    return (frozenset(str(r.get("municipality")) for r in refs),
            frozenset((urlparse(str(r.get("permit_url") or "")).hostname or "").lower() for r in refs))


def _clean_coto(raw: Any) -> str:
    text = re.sub(r"\s+", " ", str(raw or "").strip())
    return text if text in _known()[0] else OTHER


def _clean_host(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    if s.startswith(("http://", "https://")):
        s = (urlparse(s).hostname or "").lower()
    return s if _HOST_RE.match(s) and s in _known()[1] else ""


def _clean_flow_id(raw: Any) -> str:
    s = str(raw or "").strip()
    return s if _FLOW_RE.match(s) else ""


def _empty_doc() -> Dict[str, Any]:
    return {
        "version": 1,
        "updated_at": "",
        "totals": {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0},
        "by_surface": {
            "web": {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0},
            "mobile": {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0},
        },
        "by_coto": {},
        "by_day": {},
        "seen_flows": {},  # flow_id -> bitmask of recorded steps (1=opened, 2=portal_opened, 4=saved)
    }


def _step_bit(step: str) -> int:
    return {"opened": 1, "portal_opened": 2, "saved": 4}[step]


class PermitFunnelStore:
    """Stores anonymous permit-assistant funnel counters locally or in Supabase app_documents."""

    def __init__(
        self,
        local_path: Optional[Path] = None,
        documents: Optional[SupabaseDocuments] = None,
    ):
        self.local_path = local_path or (DATA_DIR / "permit_funnel_metrics.json")
        self.documents = documents

    def _read_local(self) -> Dict[str, Any]:
        if not self.local_path.exists():
            return _empty_doc()
        try:
            data = json.loads(self.local_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else _empty_doc()
        except Exception:
            return _empty_doc()

    def _write_local(self, doc: Dict[str, Any]) -> None:
        self.local_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.local_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.local_path)

    @staticmethod
    def _apply_event(
        doc: Dict[str, Any],
        *,
        step: str,
        surface: str,
        coto: str,
        portal_host: str,
        flow_id: str,
        has_document: bool,
        day_iso: str,
    ) -> bool:
        seen = doc.setdefault("seen_flows", {})
        bit = _step_bit(step)
        if flow_id:
            prev = int(seen.get(flow_id, 0) or 0)
            if prev & bit:
                return False
            seen[flow_id] = prev | bit
            if len(seen) > MAX_TRACKED_FLOWS:
                # Drop oldest inserted keys (dict preserves insertion order)
                for old_key in list(seen.keys())[: len(seen) - MAX_TRACKED_FLOWS]:
                    seen.pop(old_key, None)

        totals = doc.setdefault("totals", {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0})
        totals[step] = int(totals.get(step, 0)) + 1
        if step == "saved" and has_document:
            totals["saved_with_document"] = int(totals.get("saved_with_document", 0)) + 1

        by_surf = doc.setdefault("by_surface", {})
        surf_row = by_surf.setdefault(surface, {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0})
        surf_row[step] = int(surf_row.get(step, 0)) + 1
        if step == "saved" and has_document:
            surf_row["saved_with_document"] = int(surf_row.get("saved_with_document", 0)) + 1

        by_coto = doc.setdefault("by_coto", {})
        coto_row = by_coto.setdefault(
            coto,
            {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0, "portal_host": portal_host},
        )
        coto_row[step] = int(coto_row.get(step, 0)) + 1
        if step == "saved" and has_document:
            coto_row["saved_with_document"] = int(coto_row.get("saved_with_document", 0)) + 1
        if portal_host and not coto_row.get("portal_host"):
            coto_row["portal_host"] = portal_host

        by_day = doc.setdefault("by_day", {})
        day_row = by_day.setdefault(day_iso, {"opened": 0, "portal_opened": 0, "saved": 0, "saved_with_document": 0})
        day_row[step] = int(day_row.get(step, 0)) + 1
        if step == "saved" and has_document:
            day_row["saved_with_document"] = int(day_row.get("saved_with_document", 0)) + 1
        if len(by_day) > MAX_DAILY_BUCKETS:
            for old_day in sorted(by_day.keys())[: len(by_day) - MAX_DAILY_BUCKETS]:
                by_day.pop(old_day, None)

        doc["updated_at"] = datetime.now(timezone.utc).isoformat()
        return True

    def record(
        self,
        *,
        step: str,
        surface: str = "web",
        coto: str = "",
        portal_host: str = "",
        flow_id: str = "",
        has_document: bool = False,
        day_iso: Optional[str] = None,
    ) -> bool:
        clean_step = str(step or "").strip().lower()
        if clean_step not in VALID_STEPS:
            raise ValueError(f"Paso no válido: {step!r}. Usa uno de {', '.join(VALID_STEPS)}.")
        clean_surface = str(surface or "web").strip().lower()
        if clean_surface not in VALID_SURFACES:
            clean_surface = "web"
        clean_coto = _clean_coto(coto)
        clean_host = _clean_host(portal_host)
        clean_flow = _clean_flow_id(flow_id)
        today = (day_iso or date.today().isoformat())[:10]

        if self.documents is not None:
            @retry_on_conflict
            def _save_cloud() -> bool:
                raw, version = self.documents.get(METRIC_DOC_KEY)
                doc = raw if isinstance(raw, dict) else _empty_doc()
                changed = self._apply_event(
                    doc,
                    step=clean_step,
                    surface=clean_surface,
                    coto=clean_coto,
                    portal_host=clean_host,
                    flow_id=clean_flow,
                    has_document=bool(has_document),
                    day_iso=today,
                )
                if changed:
                    self.documents.put(METRIC_DOC_KEY, doc, version)
                return changed

            return _save_cloud()

        with _LOCK:
            doc = self._read_local()
            changed = self._apply_event(
                doc,
                step=clean_step,
                surface=clean_surface,
                coto=clean_coto,
                portal_host=clean_host,
                flow_id=clean_flow,
                has_document=bool(has_document),
                day_iso=today,
            )
            if changed:
                self._write_local(doc)
            return changed

    def summary(self) -> Dict[str, Any]:
        if self.documents is not None:
            try:
                raw, _ = self.documents.get(METRIC_DOC_KEY)
                doc = raw if isinstance(raw, dict) else _empty_doc()
            except StorageUnavailable:
                doc = _empty_doc()
        else:
            with _LOCK:
                doc = self._read_local()

        def _with_rates(row: Dict[str, Any]) -> Dict[str, Any]:
            opened = int(row.get("opened", 0))
            portal = int(row.get("portal_opened", 0))
            saved = int(row.get("saved", 0))
            with_doc = int(row.get("saved_with_document", 0))
            conv = round(100.0 * saved / opened, 1) if opened > 0 else None
            doc_conv = round(100.0 * with_doc / opened, 1) if opened > 0 else None
            return {
                "opened": opened,
                "portal_opened": portal,
                "saved": saved,
                "saved_with_document": with_doc,
                "conversion_pct": conv,
                "document_conversion_pct": doc_conv,
            }

        totals = _with_rates(doc.get("totals") or {})
        opened_total = totals["opened"]
        saved_total = totals["saved"]
        by_surface = {
            s: _with_rates((doc.get("by_surface") or {}).get(s) or {})
            for s in VALID_SURFACES
        }
        cotos_list = []
        for name, crow in (doc.get("by_coto") or {}).items():
            entry = _with_rates(crow or {})
            entry["coto"] = name
            entry["portal_host"] = str((crow or {}).get("portal_host") or "")
            cotos_list.append(entry)
        cotos_list.sort(key=lambda r: (-r["opened"], -r["saved"], r["coto"]))

        by_day = [
            {"date": d, **_with_rates(drow or {})}
            for d, drow in sorted((doc.get("by_day") or {}).items(), reverse=True)[:30]
        ]

        return {
            "updated_at": doc.get("updated_at") or "",
            "threshold_pct": 33.3,
            "meets_threshold": bool(opened_total >= 3 and (saved_total / opened_total) >= (1.0 / 3.0)),
            "totals": totals,
            "by_surface": by_surface,
            "by_coto": cotos_list,
            "by_day": by_day,
        }

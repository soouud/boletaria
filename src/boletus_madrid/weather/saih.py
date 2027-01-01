"""Lector y registrador en sombra de pluviómetros públicos SAIH Duero (`datos.chduero.es`).

Usa el JSON oficial abierto `estado_pluviometros.json` (actualizado cada 10 min, sin clave API).
Calcula la lluvia acumulada en 24h por diferencia del campo oficial `p_ahidrologico_actual_lm2`
entre dos instantáneas consecutivas, manejando de forma segura el reinicio del año hidrológico
el 1 de octubre.

Estado actual: modo recogida/validación en sombra (no altera las notas del mapa ni `daily_weather`
hasta completar la contraste contra AEMET).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import urllib.request

import yaml

from ..config import CONFIG_DIR

SAIH_DUERO_URL = (
    "https://datos.chduero.es/dataset/05988b20-50e9-4306-961b-95a0d11f138e/"
    "resource/b7689d17-262c-499d-9676-86d441bab49c/download/estado_pluviometros.json"
)
SAIH_CONFIG_PATH = CONFIG_DIR / "saih_pluviometers.yaml"
SAIH_DOC_KEY = "saih-duero-daily"
MAX_DAILY_RAIN_MM = 250.0  # sanity cap against sensor reset glitches


def load_saih_catalog(path: Path = SAIH_CONFIG_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {"source": {"url": SAIH_DUERO_URL}, "zones": {}}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {"source": {"url": SAIH_DUERO_URL}, "zones": {}}


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        v = float(str(val).replace(",", "."))
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def fetch_saih_duero_snapshot(url: str = SAIH_DUERO_URL, timeout: float = 12.0) -> Dict[str, Dict[str, Any]]:
    """Fetch live readings for all SAIH Duero rain gauges indexed by `codigo`.

    Returns `{}` on any network or parsing error (never raises into callers).
    """
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "Boletaria-WeatherSync/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return {}
    if not isinstance(raw, list):
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        code = str(item.get("codigo") or "").strip()
        if not code:
            continue
        out[code] = {
            "codigo": code,
            "actualizacion": str(item.get("actualizacion") or "").strip(),
            "p_hora_mm": _safe_float(item.get("p_hora_actual_lm2")),
            "p_anio_mm": _safe_float(item.get("p_ahidrologico_actual_lm2")),
            "temp_c": _safe_float(item.get("t_actual_c")),
        }
    return out


def compute_daily_rain_delta(
    prev_snapshot: Optional[Dict[str, Dict[str, Any]]],
    curr_snapshot: Dict[str, Dict[str, Any]],
    prev_date_iso: Optional[str] = None,
    curr_date_iso: Optional[str] = None,
) -> Dict[str, float]:
    """Compute per-gauge 24h rainfall (mm) between two consecutive daily snapshots.

    - Rejects multi-day gaps (`curr_date - prev_date != 1 day`) so missed runs never pile
      several days of rainfall onto a single date.
    - Skips frozen/stopped gauges whose `actualizacion` timestamp did not advance since
      the previous snapshot (never records a false `0.0 mm`).
    - Handles Oct 1 hydrological-year reset cleanly and rejects implausible negative or >250 mm spikes.
    """
    if not prev_snapshot or not curr_snapshot:
        return {}
    if prev_date_iso and curr_date_iso:
        try:
            gap_days = (date.fromisoformat(curr_date_iso[:10]) - date.fromisoformat(prev_date_iso[:10])).days
        except ValueError:
            gap_days = 1
        if gap_days != 1:
            return {}
    deltas: Dict[str, float] = {}
    is_oct1_reset = bool(curr_date_iso and curr_date_iso[5:10] == "10-01")
    for code, cur in curr_snapshot.items():
        cur_cum = _safe_float(cur.get("p_anio_mm"))
        prev_rec = prev_snapshot.get(code)
        if cur_cum is None or not isinstance(prev_rec, dict):
            continue
        cur_upd = str(cur.get("actualizacion") or "").strip()
        prev_upd = str(prev_rec.get("actualizacion") or "").strip()
        if cur_upd and prev_upd and cur_upd == prev_upd:
            # Gauge did not emit a newer reading since yesterday -> treat as missing, not 0 mm
            continue
        prev_cum = _safe_float(prev_rec.get("p_anio_mm"))
        if prev_cum is None:
            continue
        diff = cur_cum - prev_cum
        if diff < -0.5:
            # Hydrological year resets to 0 on Oct 1 (or sensor counter reset)
            if is_oct1_reset and 0.0 <= cur_cum <= MAX_DAILY_RAIN_MM:
                deltas[code] = round(cur_cum, 2)
            continue
        val = max(0.0, diff)
        if val <= MAX_DAILY_RAIN_MM:
            deltas[code] = round(val, 2)
    return deltas


def summarize_zones_from_snapshot(
    catalog: Dict[str, Any],
    curr_snapshot: Dict[str, Dict[str, Any]],
    daily_deltas: Optional[Dict[str, float]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Aggregate gauge readings and 24h rain deltas by comarca using inverse-distance weights."""
    deltas = daily_deltas or {}
    out: Dict[str, Dict[str, Any]] = {}
    for zid, zinfo in (catalog.get("zones") or {}).items():
        gauges: List[Dict[str, Any]] = list(zinfo.get("pluviometers") or [])
        if not gauges:
            continue
        r_sum = r_w = 0.0
        t_sum = t_w = 0.0
        active_codes: List[str] = []
        for g in gauges:
            code = str(g.get("codigo") or "").strip()
            rec = curr_snapshot.get(code)
            if not rec:
                continue
            active_codes.append(code)
            w = 1.0 / max(4.0, float(g.get("distance_km") or 10.0))
            if code in deltas:
                r_sum += w * deltas[code]
                r_w += w
            if rec.get("temp_c") is not None:
                t_sum += w * float(rec["temp_c"])
                t_w += w
        out[zid] = {
            "active_gauges": len(active_codes),
            "configured_gauges": len(gauges),
            "rain_24h_mm": round(r_sum / r_w, 2) if r_w > 0 else None,
            "temp_now_c": round(t_sum / t_w, 2) if t_w > 0 else None,
        }
    return out


def record_saih_daily_shadow(
    store: Any,
    today_iso: str,
    snapshot: Optional[Dict[str, Dict[str, Any]]] = None,
    catalog: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Record today's SAIH Duero snapshot for configured gauges into `app_documents`. Without Supabase nothing is kept.

    One reading per day, the first one. Never raises; returns a concise summary dict for sync logging.
    """
    cat = catalog if catalog is not None else load_saih_catalog()
    needed_codes = {
        str(g.get("codigo") or "").strip()
        for zinfo in (cat.get("zones") or {}).values()
        for g in (zinfo.get("pluviometers") or [])
        if g.get("codigo")
    }
    if not needed_codes:
        return {"ok": False, "reason": "no_gauges_configured"}

    raw_snap = snapshot if snapshot is not None else fetch_saih_duero_snapshot(
        url=str((cat.get("source") or {}).get("url") or SAIH_DUERO_URL)
    )
    filtered = {c: raw_snap[c] for c in sorted(needed_codes) if c in raw_snap}
    if not filtered:
        return {"ok": False, "reason": "saih_no_response"}

    # Persist rolling 45-day snapshot history in Supabase `app_documents`
    doc: Dict[str, Any] = {"days": {}}
    existing_ver = 0
    rest = getattr(store, "_rest", None)
    docs_client = None
    if rest is not None:
        try:
            from ..storage.supabase_data import SupabaseDocuments

            docs_client = SupabaseDocuments(rest)
            loaded, existing_ver = docs_client.get(SAIH_DOC_KEY)
            if isinstance(loaded, dict):
                doc = loaded
        except Exception:
            doc = {"days": {}}
            existing_ver = 0

    days_map: Dict[str, Any] = dict(doc.get("days") or {})
    if (days_map.get(today_iso) or {}).get("gauges"):
        # The first reading of the day stays: a second run hours later would make today's rain
        # cover more than 24 h and tomorrow's less.
        return {"ok": False, "reason": "already_recorded_today"}
    prev_dates = sorted(d for d in days_map.keys() if d < today_iso)
    prev_date = prev_dates[-1] if prev_dates else None
    prev_snap = (days_map[prev_date].get("gauges") if prev_date and isinstance(days_map[prev_date], dict) else None)
    gap_days: Optional[int] = None
    if prev_date:
        try:
            gap_days = (date.fromisoformat(today_iso[:10]) - date.fromisoformat(prev_date[:10])).days
        except ValueError:
            gap_days = None
    deltas = compute_daily_rain_delta(prev_snap, filtered, prev_date_iso=prev_date, curr_date_iso=today_iso)
    zone_summary = summarize_zones_from_snapshot(cat, filtered, deltas)

    days_map[today_iso] = {
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prev_date": prev_date,
        "gap_days": gap_days,
        "gauges": filtered,
        "deltas_mm": deltas,
        "zones": zone_summary,
    }
    # Keep last 45 days to stay compact (<150 KB)
    keep_keys = sorted(days_map.keys())[-45:]
    new_doc = {
        "source": "saih_duero",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "days": {k: days_map[k] for k in keep_keys},
    }
    persisted = False
    if docs_client is not None:
        try:
            docs_client.put(SAIH_DOC_KEY, new_doc, existing_ver, user_id=None)
            persisted = True
        except Exception:
            persisted = False

    return {
        "ok": True,
        "gauges_read": len(filtered),
        "gauges_configured": len(needed_codes),
        "deltas_computed": len(deltas),
        "zones_covered": sum(1 for z in zone_summary.values() if z.get("active_gauges", 0) > 0),
        "persisted_supabase": persisted,
    }

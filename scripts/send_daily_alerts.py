#!/usr/bin/env python3
"""Daily Expo push notification worker for Boletaria watched calendar days.

Designed to run via Google Cloud Scheduler / Cloud Run Job or cron.
Reads `push_tokens` and `calendar_watches` from Supabase (or `DATA_DIR / "auth.db"` in development), evaluates
microclimatic suitability using `MultiZoneEngine`, and dispatches concise Spanish
Expo Push notifications to `https://exp.host/--/api/v2/push/send`.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
import logging
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

from boletus_madrid.auth import AuthStore
from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.storage.supabase_data import documents_from_env

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_BATCH_LIMIT = 100
DEFAULT_HORIZON_DAYS = 14
DEFAULT_SCENARIO = "autumn_bloom"

logger = logging.getLogger("boletus_madrid.daily_alerts")


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _is_token_enabled(prefs_raw: Optional[str]) -> bool:
    if not prefs_raw:
        return True
    try:
        prefs = json.loads(prefs_raw)
    except (TypeError, ValueError):
        return True
    if not isinstance(prefs, dict):
        return True
    for flag in ("enabled", "push_enabled", "calendar_alerts", "daily_alerts"):
        if flag in prefs and prefs[flag] is False:
            return False
    return True


def _rating_for_pct(pct: float) -> Tuple[str, str]:
    if pct >= 70.0:
        return ("optimo", "Brote óptimo")
    if pct >= 35.0:
        return ("favorable", "Previsión favorable")
    return ("bajo", "Seguimiento diario")


def load_active_watches_and_tokens(
    db_path: Path,
    ref_date: date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]], Optional[str]]:
    """Load active calendar watches and enabled push tokens: Supabase in production, SQLite in development."""
    documents = documents_from_env()
    if documents is not None:
        max_date = ref_date + timedelta(days=max(0, horizon_days))
        watches, tokens = AuthStore(db_path=db_path, data_rest=documents.rest).list_alert_targets(
            ref_date.isoformat(), max_date.isoformat())
        by_user: Dict[str, List[Dict[str, Any]]] = {}
        for tok in tokens:
            if tok["token"].strip() and _is_token_enabled(json.dumps(tok["prefs"])):
                by_user.setdefault(tok["user_id"], []).append(tok)
        return (watches, by_user, None)
    if not db_path.exists():
        return ([], {}, f"auth_db_not_found:{db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        if not _table_exists(conn, "push_tokens") or not _table_exists(conn, "calendar_watches"):
            return ([], {}, "missing_notification_tables")

        min_iso = ref_date.isoformat()
        max_iso = (ref_date + timedelta(days=max(0, horizon_days))).isoformat()

        watch_rows = conn.execute(
            """
            SELECT id, user_id, watch_date, zone_id, species, label
            FROM calendar_watches
            WHERE watch_date >= ? AND watch_date <= ?
            ORDER BY watch_date ASC, id ASC
            """,
            (min_iso, max_iso),
        ).fetchall()

        token_rows = conn.execute(
            """
            SELECT id, user_id, token, platform, prefs_json
            FROM push_tokens
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()
    finally:
        conn.close()

    tokens_by_user: Dict[str, List[Dict[str, Any]]] = {}
    for row in token_rows:
        token_str = str(row["token"] or "").strip()
        if not token_str or not _is_token_enabled(row["prefs_json"]):
            continue
        uid = str(row["user_id"])
        tokens_by_user.setdefault(uid, []).append(
            {
                "id": row["id"],
                "user_id": uid,
                "token": token_str,
                "platform": str(row["platform"] or "unknown"),
            }
        )

    watches = [
        {
            "id": row["id"],
            "user_id": str(row["user_id"]),
            "watch_date": str(row["watch_date"]),
            "zone_id": str(row["zone_id"] or "guadarrama_lozoya"),
            "species": str(row["species"] or "edulis"),
            "label": str(row["label"] or "").strip(),
        }
        for row in watch_rows
    ]
    return (watches, tokens_by_user, None)


def evaluate_watch_summary(
    engine: MultiZoneEngine,
    zone_id: str,
    species: str,
    watch_date: str,
    ref_date: date,
    scenario: str = DEFAULT_SCENARIO,
    allow_live_weather: bool = True,
) -> Dict[str, Any]:
    """Evaluate suitability for a watched (zone, species, date) using MultiZoneEngine."""
    try:
        target = date.fromisoformat(watch_date)
        delta_days = (target - ref_date).days
    except ValueError:
        delta_days = 99

    use_live = allow_live_weather and (0 <= delta_days <= 10)
    try:
        return engine.get_summary(
            species=species,
            target_date=watch_date,
            scenario=scenario,
            use_live_weather=use_live,
            zone_id=zone_id,
            base_date=ref_date.isoformat(),
        )
    except Exception as exc:
        if use_live:
            logger.warning(
                "Live weather failed for %s/%s/%s (%s); falling back to scenario '%s'.",
                zone_id,
                species,
                watch_date,
                exc,
                scenario,
            )
            return engine.get_summary(
                species=species,
                target_date=watch_date,
                scenario=scenario,
                use_live_weather=False,
                zone_id=zone_id,
                base_date=ref_date.isoformat(),
            )
        raise


def build_expo_payload(
    token: str,
    watch: Dict[str, Any],
    summary: Dict[str, Any],
    zone_label: str,
    species_label: str,
) -> Dict[str, Any]:
    """Build a concise Spanish Expo Push notification payload for a watched day."""
    stats = summary.get("stats", {})
    max_pct = float(stats.get("max_suitability_pct", 0.0))
    mean_pct = float(stats.get("mean_suitability_pct", 0.0))
    opt_ha = float(stats.get("optimal_harvestable_ha", 0.0))
    rain_25d = float(summary.get("mean_precip_25d_mm", 0.0))

    rating_code, rating_title = _rating_for_pct(max_pct)
    watch_date = watch["watch_date"]
    try:
        d = date.fromisoformat(watch_date)
        date_short = f"{d.day:02d}/{d.month:02d}"
    except ValueError:
        date_short = watch_date

    custom_label = watch.get("label")
    title_place = custom_label or zone_label
    title = f"Boletaria · {rating_title} en {title_place}"

    ha_part = f", {opt_ha:.0f} ha óptimas" if opt_ha >= 1.0 else ""
    body = (
        f"{date_short} · {species_label}: pico {max_pct:.0f}% "
        f"(media {mean_pct:.0f}%{ha_part}, {rain_25d:.0f} mm/25d). "
        f"Abre el visor 3D para consultar sectores."
    )

    query = urllib_parse.urlencode(
        {
            "zone": summary.get("zone_id", watch["zone_id"]),
            "species": summary.get("species", watch["species"]),
            "date": watch_date,
        }
    )
    deep_link = f"https://boletaria.es/studio?{query}"

    return {
        "to": token,
        "sound": "default",
        "priority": "high" if max_pct >= 70.0 else "default",
        "title": title,
        "body": body,
        "data": {
            "url": deep_link,
            "zone_id": summary.get("zone_id", watch["zone_id"]),
            "species": summary.get("species", watch["species"]),
            "date": watch_date,
            "rating": rating_code,
            "max_suitability_pct": round(max_pct, 1),
            "mean_suitability_pct": round(mean_pct, 1),
            "optimal_harvestable_ha": round(opt_ha, 1),
        },
    }


def send_expo_push_batch(
    messages: List[Dict[str, Any]],
    endpoint: str = EXPO_PUSH_URL,
    access_token: Optional[str] = None,
    timeout_s: int = 20,
) -> List[Dict[str, Any]]:
    """Send Expo Push payloads in chunks of up to 100 messages."""
    responses: List[Dict[str, Any]] = []
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    for start in range(0, len(messages), EXPO_BATCH_LIMIT):
        chunk = messages[start : start + EXPO_BATCH_LIMIT]
        body_bytes = json.dumps(chunk, ensure_ascii=False).encode("utf-8")
        req = urllib_request.Request(endpoint, data=body_bytes, headers=headers, method="POST")
        try:
            with urllib_request.urlopen(req, timeout=timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw) if raw else {}
                responses.append({"status": resp.status, "count": len(chunk), "response": parsed})
        except urllib_error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            logger.error("Expo Push HTTP %s: %s", exc.code, err_body)
            responses.append({"status": exc.code, "count": len(chunk), "error": err_body})
        except urllib_error.URLError as exc:
            logger.error("Expo Push network error: %s", exc.reason)
            responses.append({"status": 0, "count": len(chunk), "error": str(exc.reason)})
    return responses


def run_daily_alerts(
    db_path: Path,
    ref_date: date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    min_suitability: float = 0.0,
    scenario: str = DEFAULT_SCENARIO,
    dry_run: bool = False,
    allow_live_weather: bool = True,
) -> Dict[str, Any]:
    """Evaluate all watched days and send (or preview) Expo Push notifications."""
    watches, tokens_by_user, note = load_active_watches_and_tokens(
        db_path=db_path,
        ref_date=ref_date,
        horizon_days=horizon_days,
    )

    total_tokens = sum(len(v) for v in tokens_by_user.values())
    if not watches or not tokens_by_user:
        return {
            "dry_run": dry_run,
            "reference_date": ref_date.isoformat(),
            "horizon_days": horizon_days,
            "db_path": str(db_path),
            "note": note or ("no_active_watches" if not watches else "no_registered_tokens"),
            "watches_found": len(watches),
            "tokens_found": total_tokens,
            "evaluations_run": 0,
            "payloads_built": 0,
            "sent_batches": [],
            "payloads": [],
        }

    zones_cfg = load_zones_config()
    species_cfg = load_species_profiles()
    engine = MultiZoneEngine()

    eval_cache: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    payloads: List[Dict[str, Any]] = []

    for watch in watches:
        user_tokens = tokens_by_user.get(watch["user_id"])
        if not user_tokens:
            continue

        zid = watch["zone_id"] if watch["zone_id"] in zones_cfg else engine.default_zone_id
        sp = watch["species"] if watch["species"] in species_cfg else "edulis"
        wdate = watch["watch_date"]
        cache_key = (zid, sp, wdate)

        if cache_key not in eval_cache:
            eval_cache[cache_key] = evaluate_watch_summary(
                engine=engine,
                zone_id=zid,
                species=sp,
                watch_date=wdate,
                ref_date=ref_date,
                scenario=scenario,
                allow_live_weather=allow_live_weather,
            )

        summary = eval_cache[cache_key]
        max_pct = float(summary.get("stats", {}).get("max_suitability_pct", 0.0))
        if max_pct < min_suitability:
            continue

        zone_label = zones_cfg[zid].short_name if zid in zones_cfg else zid
        species_label = species_cfg[sp].get("scientific_name", sp) if sp in species_cfg else sp

        for tok in user_tokens:
            payloads.append(
                build_expo_payload(
                    token=tok["token"],
                    watch=watch,
                    summary=summary,
                    zone_label=zone_label,
                    species_label=species_label,
                )
            )

    sent_batches: List[Dict[str, Any]] = []
    if not dry_run and payloads:
        expo_token = os.environ.get("EXPO_ACCESS_TOKEN") or None
        sent_batches = send_expo_push_batch(payloads, access_token=expo_token)

    return {
        "dry_run": dry_run,
        "reference_date": ref_date.isoformat(),
        "horizon_days": horizon_days,
        "db_path": str(db_path),
        "note": note,
        "watches_found": len(watches),
        "tokens_found": total_tokens,
        "evaluations_run": len(eval_cache),
        "payloads_built": len(payloads),
        "sent_batches": sent_batches,
        "payloads": payloads,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evalúa días vigilados en Boletaria y envía alertas push vía Expo."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(os.environ.get("BOLETARIA_AUTH_DB", str(DATA_DIR / "auth.db"))),
        help="Ruta a auth.db (por defecto: DATA_DIR/auth.db).",
    )
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Fecha de referencia YYYY-MM-DD (por defecto: hoy).",
    )
    parser.add_argument(
        "--horizon-days",
        type=int,
        default=DEFAULT_HORIZON_DAYS,
        help="Ventana de días futuros a evaluar (por defecto: 14).",
    )
    parser.add_argument(
        "--min-suitability",
        type=float,
        default=0.0,
        help="Umbral mínimo de idoneidad pico (%) para emitir alerta (por defecto: 0).",
    )
    parser.add_argument(
        "--scenario",
        default=DEFAULT_SCENARIO,
        help="Escenario meteorológico de respaldo fuera de +10d (por defecto: autumn_bloom).",
    )
    parser.add_argument(
        "--no-live-weather",
        action="store_true",
        help="Desactivar consultas meteorológicas en vivo y usar siempre el escenario indicado.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Calcula y muestra el resumen JSON sin realizar llamadas HTTP a Expo.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, os.environ.get("BOLETARIA_LOG_LEVEL", "INFO").upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    try:
        ref_date = date.fromisoformat(args.date)
    except ValueError:
        logger.error("Fecha inválida para --date: %s (usa YYYY-MM-DD)", args.date)
        return 2

    result = run_daily_alerts(
        db_path=args.db,
        ref_date=ref_date,
        horizon_days=args.horizon_days,
        min_suitability=args.min_suitability,
        scenario=args.scenario,
        dry_run=args.dry_run,
        allow_live_weather=not args.no_live_weather,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

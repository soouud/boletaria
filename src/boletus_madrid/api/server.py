"""Flask REST & WebMercator 3D Terrain-RGB / Layer Tile Server."""

import base64
import calendar as _calendar
import math
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from flask import Flask, Response, jsonify, request, send_from_directory

from ..account import AccountStore
from ..account.store import VALID_SPECIES, VALID_ZONES
from ..config import PROJECT_ROOT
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
from ..geo.crs import utm30n_to_wgs84
from ..model.engine import BoletusEngine, MultiZoneEngine
from ..model.findings import FindingsStore
from ..recolector import QuotaExceededError, RecolectorService
from ..reports import evaluate_audit_points, generate_audit_report_pdf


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


def create_app(
    engine: Optional[object] = None,
    findings_store: Optional[FindingsStore] = None,
    account_store: Optional[AccountStore] = None,
    account_path: Optional[Path] = None,
    dev_store: Optional[DevPlatformStore] = None,
    recolector_service: Optional[RecolectorService] = None,
) -> Flask:
    web_dir = PROJECT_ROOT / "web"
    app = Flask(__name__, static_folder=str(web_dir), static_url_path="/static")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    store = findings_store
    if engine is not None:
        eng = engine
        if store is None:
            store = getattr(eng, "findings_store", None) or FindingsStore()
            eng.findings_store = store
    else:
        store = store or FindingsStore()
        try:
            eng = MultiZoneEngine(findings_store=store)
        except Exception:
            eng = BoletusEngine(findings_store=store)
    acc_store = account_store or AccountStore(account_path=account_path)
    d_store = dev_store or DevPlatformStore()
    rec_svc = recolector_service or RecolectorService(engine=eng, account_store=acc_store)

    @app.after_request
    def _add_cors_headers(resp: Response) -> Response:
        resp.headers.setdefault("Access-Control-Allow-Origin", "*")
        resp.headers.setdefault("Access-Control-Allow-Headers", "Content-Type, Authorization")
        resp.headers.setdefault("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        return resp

    @app.before_request
    def _handle_cors_preflight():
        if request.method == "OPTIONS":
            resp = app.make_default_options_response()
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            return resp
        return None

    @app.route("/", methods=["GET"])
    def index():
        return send_from_directory(str(web_dir), "landing.html")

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
        return send_from_directory(str(web_dir), "ayuda_modelo.html")

    @app.route("/ayuda/boletaculo-privado", methods=["GET"])
    def ayuda_privado():
        return send_from_directory(str(web_dir), "ayuda_privado.html")

    @app.route("/ayuda/microclima-3d", methods=["GET"])
    def ayuda_microclima():
        return send_from_directory(str(web_dir), "ayuda_microclima.html")

    @app.route("/ayuda/evolucion-10-dias", methods=["GET"])
    def ayuda_evolucion():
        return send_from_directory(str(web_dir), "ayuda_evolucion.html")

    @app.route("/negocio", methods=["GET"])
    def negocio():
        return send_from_directory(str(web_dir), "negocio.html")

    @app.route("/qa", methods=["GET"])
    def qa():
        return send_from_directory(str(web_dir), "qa.html")

    @app.route("/compromiso", methods=["GET"])
    def compromiso():
        return send_from_directory(str(web_dir), "compromiso.html")

    @app.route("/cuenta", methods=["GET"])
    def cuenta():
        return send_from_directory(str(web_dir), "cuenta.html")

    @app.route("/recolector", methods=["GET"])
    def recolector_page():
        return send_from_directory(str(web_dir), "recolector.html")

    @app.route("/tutoriales", methods=["GET"])
    def tutoriales():
        return send_from_directory(str(web_dir), "tutoriales.html")

    @app.route("/contacto", methods=["GET"])
    def contacto():
        return send_from_directory(str(web_dir), "contacto.html")

    @app.route("/api/contact", methods=["POST"])
    def api_contact():
        payload = request.get_json(silent=True) or {}
        try:
            saved = acc_store.save_contact_message(
                name=payload.get("name", ""),
                email=payload.get("email", ""),
                topic=payload.get("topic", "general"),
                subject=payload.get("subject", "Consulta Boletaria"),
                message=payload.get("message", ""),
                metadata=payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {},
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

    def _resolve_custom_zone_param(req_zone_id: Optional[str]) -> Tuple[Optional[str], Optional[Dict[str, Any]], Optional[Tuple[float, float, float]]]:
        """If `req_zone_id` is a saved custom favorite zone (`cz-...`), return (base_zone_id, custom_zone, circle)."""
        zid = str(req_zone_id or "").strip() or None
        if not zid:
            return None, None, None
        cz = acc_store.get_custom_zone(zid)
        if cz:
            base_id = str(cz.get("base_zone_id") or VALID_ZONES[0])
            circle = (float(cz["center_lon"]), float(cz["center_lat"]), float(cz["radius_km"]))
            return base_id, cz, circle
        return zid, None, None

    @app.route("/api/account", methods=["GET"])
    def get_account():
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/login", methods=["POST"])
    def account_login():
        payload = request.get_json(silent=True) or {}
        try:
            acc_store.login(
                email=payload.get("email", ""),
                name=payload.get("name"),
                avatar_id=payload.get("avatar_id"),
            )
            return jsonify(acc_store.build_payload(store.list_findings()))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/register", methods=["POST"])
    def account_register():
        payload = request.get_json(silent=True) or {}
        try:
            acc_store.register(
                name=payload.get("name", ""),
                email=payload.get("email", ""),
                avatar_id=payload.get("avatar_id"),
                favorite_zone=payload.get("favorite_zone"),
                favorite_species=payload.get("favorite_species"),
            )
            return jsonify(acc_store.build_payload(store.list_findings())), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/profile", methods=["POST"])
    def account_profile():
        payload = request.get_json(silent=True) or {}
        try:
            acc_store.update_profile(
                name=payload.get("name"),
                email=payload.get("email"),
                avatar_id=payload.get("avatar_id"),
                favorite_zone=payload.get("favorite_zone"),
                favorite_species=payload.get("favorite_species"),
                recolector_waitlist=payload.get("recolector_waitlist"),
                plan=payload.get("plan"),
            )
            return jsonify(acc_store.build_payload(store.list_findings()))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/account/custom-zones", methods=["GET"])
    def account_list_custom_zones():
        return jsonify({"custom_zones": acc_store.list_custom_zones()})

    @app.route("/api/account/custom-zones", methods=["POST"])
    def account_add_custom_zone():
        payload = request.get_json(silent=True) or {}
        try:
            c_lon = float(payload.get("center_lon"))
            c_lat = float(payload.get("center_lat"))
        except (TypeError, ValueError):
            return jsonify({"error": "Coordenadas de centro inválidas."}), 400
        radius_km = payload.get("radius_km", 1.5)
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
            created = acc_store.add_custom_zone(
                name=payload.get("name", ""),
                center_lon=c_lon,
                center_lat=c_lat,
                radius_km=float(radius_km),
                base_zone_id=base_zone_id,
                set_favorite=bool(payload.get("set_favorite", False)),
                shape=payload.get("shape"),
                polygon=payload.get("polygon"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({**acc_store.build_payload(store.list_findings()), "custom_zone": created}), 201

    @app.route("/api/account/custom-zones/<zone_id>", methods=["DELETE"])
    def account_delete_custom_zone(zone_id: str):
        if not acc_store.delete_custom_zone(zone_id):
            return jsonify({"error": "Zona favorita no encontrada."}), 404
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/permits", methods=["POST"])
    def account_add_permit():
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
            created = acc_store.add_permit(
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
        return jsonify({**acc_store.build_payload(store.list_findings()), "permit": created}), 201

    @app.route("/api/account/permits/<permit_id>/document", methods=["POST"])
    def account_upload_permit_document(permit_id: str):
        up = request.files.get("document") or request.files.get("file") or next(iter(request.files.values()), None)
        if up is None:
            return jsonify({"error": "Adjunta un archivo PDF o imagen."}), 400
        try:
            updated = acc_store.attach_permit_document(
                permit_id=permit_id,
                document_bytes=up.read(),
                document_filename=up.filename or "",
                document_mime=up.mimetype or "",
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if updated is None:
            return jsonify({"error": "Permiso no encontrado."}), 404
        return jsonify({**acc_store.build_payload(store.list_findings()), "permit": updated})

    @app.route("/api/account/permits/<permit_id>/document", methods=["GET"])
    def account_get_permit_document(permit_id: str):
        found = acc_store.get_permit_document(permit_id)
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
        if not acc_store.delete_permit(permit_id):
            return jsonify({"error": "Permiso no encontrado."}), 404
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/reports", methods=["GET"])
    def account_reports():
        return jsonify({"reports": acc_store.build_payload(store.list_findings())["reports"]})

    @app.route("/api/account/reports/<report_id>/pdf", methods=["GET"])
    def account_report_pdf(report_id: str):
        found = acc_store.get_report_pdf(report_id)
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
        if not acc_store.delete_report(report_id):
            return jsonify({"error": "Informe no encontrado."}), 404
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/images", methods=["GET"])
    def account_images():
        return jsonify({"vision_images": acc_store.build_payload(store.list_findings())["vision_images"]})

    @app.route("/api/account/images/<image_id>/file", methods=["GET"])
    def account_image_file(image_id: str):
        found = acc_store.get_vision_image_file(image_id)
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
        if not acc_store.delete_vision_image(image_id):
            return jsonify({"error": "Imagen no encontrada."}), 404
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/harvests", methods=["POST"])
    def account_add_harvest():
        payload = request.get_json(silent=True) or {}
        h_date = str(payload.get("date") or date.today().isoformat())[:10]
        h_species = str(payload.get("species") or "edulis").strip()
        h_notes = str(payload.get("notes") or "")
        h_zone = payload.get("zone")
        loc_label = str(payload.get("location_label") or "").strip()

        raw_lon = payload.get("lon")
        raw_lat = payload.get("lat")
        lon_f: Optional[float] = None
        lat_f: Optional[float] = None
        if raw_lon not in (None, "") and raw_lat not in (None, ""):
            try:
                lon_f = float(raw_lon)
                lat_f = float(raw_lat)
            except (TypeError, ValueError):
                return jsonify({"error": "Coordenadas de ubicación inválidas."}), 400
            if not (math.isfinite(lon_f) and math.isfinite(lat_f)):
                return jsonify({"error": "Coordenadas de ubicación inválidas."}), 400

        try:
            created = acc_store.add_harvest(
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

        sync_pin = payload.get("sync_pin", True)
        if sync_pin and lon_f is not None and lat_f is not None:
            finding_rec = store.add_finding(
                species=created["species"],
                lon=lon_f,
                lat=lat_f,
                target_date=created["date"],
                found=True,
                notes=created.get("notes", ""),
                kg=created["kg"],
            )
            eng.invalidate_cache()
            created["finding_id"] = finding_rec["id"]

        return jsonify({**acc_store.build_payload(store.list_findings()), "harvest": created}), 201

    @app.route("/api/account/harvests/<harvest_id>", methods=["DELETE"])
    def account_delete_harvest(harvest_id: str):
        if not acc_store.delete_harvest(harvest_id):
            return jsonify({"error": "Registro de colecta no encontrado."}), 404
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/account/calendar", methods=["GET"])
    def account_calendar():
        user = acc_store.get_user()
        today = date.today()
        req_zone = request.args.get("zone") or user.get("favorite_zone") or VALID_ZONES[0]
        base_zone, custom_zone, custom_circle = _resolve_custom_zone_param(req_zone)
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
        fc_end = today + timedelta(days=10)
        zone_eng = eng.engines[zone] if multi else eng
        legal_mask = np.rint(zone_eng.static["legal_zone"]).astype(np.int16) != 0
        if custom_circle is not None:
            cmask = zone_eng.build_circle_mask(custom_circle[0], custom_circle[1], custom_circle[2])
            if np.any(cmask):
                legal_mask = legal_mask & cmask

        fc: Dict[str, Any] = {}
        fc_days: Dict[str, Dict[str, Any]] = {}
        try:
            if not (month_end < today or month_start > fc_end):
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
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        def _best_legal_spot(eval_res: Dict[str, Any]):
            if not np.any(legal_mask):
                c_lon = custom_circle[0] if custom_circle else 0.5 * (zone_eng.cfg.bbox_wgs84.min_lon + zone_eng.cfg.bbox_wgs84.max_lon)
                c_lat = custom_circle[1] if custom_circle else 0.5 * (zone_eng.cfg.bbox_wgs84.min_lat + zone_eng.cfg.bbox_wgs84.max_lat)
                return 0.0, round(float(c_lon), 5), round(float(c_lat), 5), 0.0
            suit = eval_res["final_suitability"]
            masked = np.where(legal_mask, suit, -1.0)
            flat_idx = int(np.argmax(masked))
            best_r, best_c = divmod(flat_idx, suit.shape[1])
            best_val = float(suit[best_r, best_c])
            if best_val <= 0.0 and "static_habitat" in eval_res:
                stat_masked = np.where(legal_mask, eval_res["static_habitat"], -1.0)
                flat_idx = int(np.argmax(stat_masked))
                best_r, best_c = divmod(flat_idx, suit.shape[1])
                best_val = float(suit[best_r, best_c])
            x_arr, y_arr = zone_eng.grid.rowcol_to_xy(np.array([best_r]), np.array([best_c]))
            lon_arr, lat_arr = utm30n_to_wgs84(x_arr, y_arr)
            t_lon = round(float(lon_arr[0]), 5)
            t_lat = round(float(lat_arr[0]), 5)
            t_elev = round(float(zone_eng.static["dem"][best_r, best_c]), 0)
            pct_val = round(best_val * 100.0, 1)
            return pct_val, t_lon, t_lat, t_elev

        # Index user's harvests & positive Studio findings by date for overlay & monthly totals
        all_harvests = list(user.get("harvests") or [])
        harvests_by_date: Dict[str, List[Dict[str, Any]]] = {}
        for h in all_harvests:
            h_date = str(h.get("date") or "")[:10]
            if h_date:
                harvests_by_date.setdefault(h_date, []).append(h)

        pos_findings_by_date: Dict[str, List[Dict[str, Any]]] = {}
        for f_item in store.list_findings():
            if f_item.get("found"):
                f_date = str(f_item.get("date") or "")[:10]
                if f_date:
                    pos_findings_by_date.setdefault(f_date, []).append(f_item)

        days: List[Dict[str, Any]] = []
        total_month_kg = 0.0
        for dnum in range(1, n_days + 1):
            d = date(year, month, dnum)
            iso = d.isoformat()
            fcd = fc_days.get(iso)
            if fcd is not None:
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
            else:
                ev = zone_eng.evaluate(
                    species=species,
                    target_date=iso,
                    scenario="climatology",
                    use_live_weather=False,
                )
                w_day = zone_eng._get_weather_for_date(
                    iso,
                    scenario="climatology",
                    use_live_weather=False,
                )
                day_scenario = "climatology"
                precip = float(w_day.precip_mm[-1])
                is_fc = False

            pct, t_lon, t_lat, t_elev = _best_legal_spot(ev)
            day_harvests = harvests_by_date.get(iso, [])
            day_pos_pins = pos_findings_by_date.get(iso, [])
            day_kg = round(sum(float(h.get("kg", 0.0)) for h in day_harvests), 2)
            total_month_kg += day_kg

            studio_url = (
                f"/studio?zone={req_zone}&species={species}&date={iso}"
                f"&lon={t_lon:.5f}&lat={t_lat:.5f}&scenario={day_scenario}"
            )
            days.append({
                "date": iso,
                "day": dnum,
                "weekday": WEEKDAYS_ES[d.weekday()],
                "suitability_pct": pct,
                "rating": _calendar_rating(pct),
                "precip_mm": round(precip, 1),
                "scenario": day_scenario,
                "is_forecast": is_fc,
                "is_historical": bool(d > fc_end),
                "is_today": d == today,
                "target_lon": t_lon,
                "target_lat": t_lat,
                "target_elev_m": t_elev,
                "studio_url": studio_url,
                "harvests": day_harvests,
                "harvests_kg": day_kg,
                "has_find": bool(day_harvests or day_pos_pins),
            })

        total_season_kg = round(sum(float(h.get("kg", 0.0)) for h in all_harvests), 2)
        ranked = sorted(days, key=lambda x: (-x["suitability_pct"], x["date"]))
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
            best = ranked[0]
            if best["is_forecast"]:
                basis_note = "según la previsión meteorológica activa (+10 días)"
            elif best["is_historical"]:
                basis_note = "estimada con serie histórica climática AEMET (> +10 días; se afinará al entrar en la ventana de 10 días)"
            else:
                basis_note = "según referencia climática de temporada"
            recommendation = (
                f"Mejor ventana en {month_name} de {year}: {best['weekday']} {best['day']} "
                f"({best['suitability_pct']:.0f}% de idoneidad máxima recolectable para {species_name} en {zone_name}, {basis_note})."
            )
        else:
            has_hist_only = all(d["is_historical"] for d in days)
            hist_suffix = " (estimación de serie histórica AEMET > +10 días)" if has_hist_only else ""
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
            "total_month_kg": round(total_month_kg, 2),
            "total_season_kg": total_season_kg,
            "days": days,
            "best_days": best_days,
            "recommendation": recommendation,
        })

    @app.route("/api/account/logout", methods=["POST"])
    def account_logout():
        acc_store.logout()
        return jsonify(acc_store.build_payload(store.list_findings()))

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "pilot": eng.cfg.name,
            "grid": {
                "crs": eng.grid.crs,
                "width": eng.grid.width,
                "height": eng.grid.height,
                "resolution_m": eng.grid.resolution_m,
            },
        })

    @app.route("/api/zones", methods=["GET"])
    def zones():
        return jsonify(eng.get_zones_geojson())

    @app.route("/api/cotos", methods=["GET"])
    def cotos():
        return jsonify(eng.get_cotos_geojson())

    @app.route("/api/contours", methods=["GET"])
    def contours():
        try:
            step_m = int(request.args.get("step", "100"))
        except ValueError:
            step_m = 100
        step_m = max(25, min(step_m, 500))
        return jsonify(eng.get_contours_geojson(step_m=step_m))

    @app.route("/api/weather_status", methods=["GET"])
    def weather_status():
        return jsonify(eng.get_weather_status())

    @app.route("/api/findings", methods=["GET"])
    def get_findings():
        species = request.args.get("species") or None
        return jsonify({
            "items": store.list_findings(species=species),
            "geojson": store.to_geojson(species=species),
        })

    @app.route("/api/findings", methods=["POST"])
    def create_finding():
        payload = request.get_json(silent=True) or {}
        try:
            lon = float(payload["lon"])
            lat = float(payload["lat"])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "Fields 'lon' and 'lat' (float) are required."}), 400

        species = str(payload.get("species", "edulis"))
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400

        target_date = str(payload.get("date") or date.today().isoformat())[:10]
        found = bool(payload.get("found", True))
        notes = str(payload.get("notes", ""))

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
        )
        eng.invalidate_cache()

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
                    zone_val = acc_store.get_user().get("favorite_zone") or VALID_ZONES[0]
            try:
                harv = acc_store.add_harvest(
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
        payload = request.get_json(silent=True) or {}
        species = str(payload.get("species", "")).strip()
        if species not in eng.profiles:
            return jsonify({"error": f"Unknown species '{species}'."}), 400
        updated = store.update_finding(finding_id, species=species)
        if not updated:
            return jsonify({"error": "Finding not found."}), 404
        eng.invalidate_cache()
        return jsonify(updated)

    @app.route("/api/findings/<int:finding_id>", methods=["DELETE"])
    def remove_finding(finding_id: int):
        deleted = store.delete_finding(finding_id)
        if not deleted:
            return jsonify({"error": "Finding not found."}), 404
        eng.invalidate_cache()
        return jsonify({"deleted": True, "id": finding_id})

    @app.route("/api/improving_sectors", methods=["GET"])
    def improving_sectors():
        species = request.args.get("species", "edulis")
        base_date = request.args.get("date") or date.today().isoformat()
        days = int(request.args.get("days", "10"))
        scenario = request.args.get("scenario", "autumn_bloom")
        live = request.args.get("live", "false").lower() == "true"
        raw_zone_id = request.args.get("zone") or None
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id)
        top_n = max(1, min(int(request.args.get("top_n", "5")), 10))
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
            if custom_zone:
                data["zone_id"] = raw_zone_id
                data["zone_name"] = custom_zone["name"]
            return jsonify(data)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/forecast", methods=["GET"])
    def forecast():
        species = request.args.get("species", "edulis")
        base_date = request.args.get("date") or date.today().isoformat()
        days = int(request.args.get("days", "10"))
        scenario = request.args.get("scenario", "autumn_bloom")
        raw_zone_id = request.args.get("zone", None)
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id)
        live = request.args.get("live", "false").lower() == "true"
        lon = request.args.get("lon")
        lat = request.args.get("lat")
        lon_f = float(lon) if lon is not None else None
        lat_f = float(lat) if lat is not None else None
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
            if custom_zone:
                data["zone_id"] = raw_zone_id
                data["zone_name"] = custom_zone["name"]
            return jsonify(data)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/species", methods=["GET"])
    def list_species():
        return jsonify({
            k: {
                "scientific_name": v["scientific_name"],
                "common_name": v["common_name"],
                "summary": v.get("summary", ""),
                "season": v.get("season", ""),
                "habitat": v.get("habitat", ""),
                "image_url": v.get("image_url", f"/static/images/{k}.png"),
                "elevation_m": v["elevation_m"],
                "soil_temp_c": v["soil_temp_c"],
            }
            for k, v in eng.profiles.items()
        })

    @app.route("/api/summary", methods=["GET"])
    def summary():
        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        raw_zone_id = request.args.get("zone", None)
        zone_id, custom_zone, custom_circle = _resolve_custom_zone_param(raw_zone_id)
        live = request.args.get("live", "false").lower() == "true"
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
            if custom_zone:
                data["zone_id"] = raw_zone_id
                data["pilot_name"] = custom_zone["name"]
                data["zone_name"] = custom_zone["name"]
                data["custom_zone"] = custom_zone
            return jsonify(data)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/inspect", methods=["GET"])
    def inspect_point():
        try:
            lon = float(request.args["lon"])
            lat = float(request.args["lat"])
        except (KeyError, ValueError):
            return jsonify({"error": "Parameters 'lon' and 'lat' (float) are required."}), 400

        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        hour_solar = float(request.args.get("hour", "13.0"))
        live = request.args.get("live", "false").lower() == "true"
        raw_zone = request.args.get("zone") or None
        zone, _, _ = _resolve_custom_zone_param(raw_zone)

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
                **inspect_kw,
            )
            return jsonify(data)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/tiles/terrain/<int:z>/<int:x>/<int:y>.png", methods=["GET"])
    def terrain_tile(z: int, x: int, y: int):
        png_bytes = eng.render_terrain_rgb_tile(z, x, y)
        return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.route("/tiles/layer/<string:layer>/<int:z>/<int:x>/<int:y>.png", methods=["GET"])
    def layer_tile(layer: str, z: int, x: int, y: int):
        species = request.args.get("species", "edulis")
        target_date = request.args.get("date") or date.today().isoformat()
        base_date = request.args.get("base_date") or None
        scenario = request.args.get("scenario", "autumn_bloom")
        hour_solar = float(request.args.get("hour", "13.0"))
        live = request.args.get("live", "false").lower() == "true"
        hide_prohibited = request.args.get("hide_prohibited", "true").lower() == "true"

        try:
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
            return Response(png_bytes, mimetype="image/png", headers={"Cache-Control": "no-store"})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/audit-report", methods=["POST"])
    def audit_report():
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
            saved = acc_store.save_report(audit_data, pdf_bytes)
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

    # ------------------------------------------------------------------ /dev
    @app.route("/dev", methods=["GET"])
    def dev_console():
        return send_from_directory(str(web_dir), "dev.html")

    @app.route("/api/dev/overview", methods=["GET"])
    def dev_overview():
        return jsonify(build_overview(d_store.data_dir))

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
        if not any(int(f["id"]) == finding_id for f in store.list_findings()):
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
            return jsonify(build_active_learning(eng, store, d_store, species=species, target_date=target_date))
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
        plan_override = request.args.get("plan") or None
        return jsonify(rec_svc.get_status(plan_override=plan_override))

    @app.route("/api/recolector/daily-brief", methods=["POST"])
    def recolector_daily_brief():
        payload = request.get_json(silent=True) or {}
        try:
            lon_f = _parse_opt_float(payload.get("lon"))
            lat_f = _parse_opt_float(payload.get("lat"))
            result = rec_svc.generate_daily_brief(
                zone_id=payload.get("zone") or payload.get("zone_id") or None,
                date_iso=payload.get("date") or payload.get("date_iso") or None,
                species=payload.get("species") or None,
                scenario=str(payload.get("scenario") or "autumn_bloom"),
                use_live_weather=bool(payload.get("live", False)),
                lon=lon_f,
                lat=lat_f,
                plan_override=payload.get("plan") or None,
            )
            return jsonify(result)
        except QuotaExceededError as exc:
            return jsonify({"error": str(exc), "quota": exc.quota}), 429
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/recolector/chat", methods=["POST"])
    def recolector_chat():
        payload = request.get_json(silent=True) or {}
        try:
            lon_f = _parse_opt_float(payload.get("lon"))
            lat_f = _parse_opt_float(payload.get("lat"))
            result = rec_svc.chat(
                message=str(payload.get("message") or ""),
                preset_id=payload.get("preset") or payload.get("preset_id") or None,
                zone_id=payload.get("zone") or payload.get("zone_id") or None,
                date_iso=payload.get("date") or payload.get("date_iso") or None,
                species=payload.get("species") or None,
                scenario=str(payload.get("scenario") or "autumn_bloom"),
                use_live_weather=bool(payload.get("live", False)),
                lon=lon_f,
                lat=lat_f,
                plan_override=payload.get("plan") or None,
            )
            return jsonify(result)
        except QuotaExceededError as exc:
            return jsonify({"error": str(exc), "quota": exc.quota}), 429
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/recolector/vision", methods=["POST"])
    def recolector_vision():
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

        try:
            result = rec_svc.analyze_photo(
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

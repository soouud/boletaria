from datetime import date
import io
from urllib.parse import parse_qs, urlparse
from PIL import Image

from boletus_madrid.account import AVATAR_CATALOG, AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore


EXPECTED_AVATAR_URLS = [
    "/static/images/avatars/avatar_01_explorador.png",
    "/static/images/avatars/avatar_02_micologo.png",
    "/static/images/avatars/avatar_03_montanero.png",
    "/static/images/avatars/avatar_04_fotografo.png",
    "/static/images/avatars/avatar_05_chef.png",
    "/static/images/avatars/avatar_06_botanico.png",
    "/static/images/avatars/avatar_07_guardabosques.png",
    "/static/images/avatars/avatar_08_meteorologo.png",
    "/static/images/avatars/avatar_09_cartografo.png",
    "/static/images/avatars/avatar_10_artesano.png",
]


def _make_test_client(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    findings_store = FindingsStore(db_path=tmp_path / "findings.db")
    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=findings_store)
    account_store = AccountStore(account_path=tmp_path / "user_account.json")
    app = create_app(engine=engine, findings_store=findings_store, account_store=account_store)
    return app.test_client(), account_store, findings_store


def test_account_lifecycle_and_private_model(tmp_path):
    client, account_store, _ = _make_test_client(tmp_path)

    # 1. Initial state is signed out with empty private model and 10 avatars
    r_init = client.get("/api/account")
    assert r_init.status_code == 200
    data = r_init.get_json()
    assert data["platform_version"] == "Beta v0"
    assert data["engine_name"] == "Boletáculo®"
    assert data["engine_version"] == "v0.4"
    assert data["user"]["signed_in"] is False
    assert data["user"]["plan"] == "Beta · Recolector+"
    assert data["access"] == {
        "can_view_investors": False,
        "can_view_technology": False,
        "plan_locked": False,
    }
    assert len(data["avatars"]) == 10
    assert [a["url"] for a in data["avatars"]] == EXPECTED_AVATAR_URLS
    assert data["private_model"]["total_pins"] == 0
    assert data["private_model"]["calibration_status"] == "Base (sin chinchetas privadas)"
    assert data["private_model"]["privacy_mode"] == "Aislado en tu cuenta · Zero-leak"
    assert data["private_model"]["radius_m"] == 180
    assert data["private_model"]["active_niche_days"] == 12

    # 2. Register creates profile and signs user in
    r_reg = client.post(
        "/api/account/register",
        json={
            "name": "Elena Sierra",
            "email": "elena@boletaria.es",
            "avatar_id": "avatar_04_fotografo",
            "favorite_zone": "sierra_rincon",
            "favorite_species": "pinophilus",
        },
    )
    assert r_reg.status_code == 201
    reg = r_reg.get_json()
    assert reg["user"]["signed_in"] is True
    assert reg["user"]["name"] == "Elena Sierra"
    assert reg["user"]["email"] == "elena@boletaria.es"
    assert reg["user"]["avatar_id"] == "avatar_04_fotografo"
    assert reg["user"]["avatar_url"] == "/static/images/avatars/avatar_04_fotografo.png"
    assert reg["user"]["favorite_zone"] == "sierra_rincon"
    assert reg["user"]["favorite_species"] == "pinophilus"

    # Persistence check across store reload
    reloaded = AccountStore(account_path=account_store.account_path)
    assert reloaded.get_user()["signed_in"] is True
    assert reloaded.get_user()["avatar_id"] == "avatar_04_fotografo"

    # 3. Profile update changes avatar and preferences
    r_prof = client.post(
        "/api/account/profile",
        json={
            "name": "Elena Montaña",
            "avatar_id": "avatar_09_cartografo",
            "favorite_zone": "alto_guadarrama",
            "favorite_species": "edulis",
        },
    )
    assert r_prof.status_code == 200
    prof = r_prof.get_json()
    assert prof["user"]["name"] == "Elena Montaña"
    assert prof["user"]["avatar_id"] == "avatar_09_cartografo"
    assert prof["user"]["avatar_url"] == "/static/images/avatars/avatar_09_cartografo.png"
    assert prof["user"]["favorite_zone"] == "alto_guadarrama"
    assert prof["user"]["favorite_species"] == "edulis"

    # Invalid avatar rejected cleanly
    r_bad_av = client.post("/api/account/profile", json={"avatar_id": "avatar_99_invalido"})
    assert r_bad_av.status_code == 400

    # 4. Logout sets signed_in=False while retaining profile info
    r_out = client.post("/api/account/logout")
    assert r_out.status_code == 200
    assert r_out.get_json()["user"]["signed_in"] is False
    assert r_out.get_json()["user"]["avatar_id"] == "avatar_09_cartografo"

    # 5. Login signs user back in and rejects invalid email
    r_bad_login = client.post("/api/account/login", json={"email": "not-an-email"})
    assert r_bad_login.status_code == 400

    r_in = client.post(
        "/api/account/login",
        json={"email": "elena@boletaria.es", "avatar_id": "avatar_02_micologo"},
    )
    assert r_in.status_code == 200
    in_user = r_in.get_json()["user"]
    assert in_user["signed_in"] is True
    assert in_user["avatar_id"] == "avatar_02_micologo"

    # 6. Private model dynamically reflects added & deleted findings
    f1 = client.post(
        "/api/findings",
        json={"species": "edulis", "lon": -3.83, "lat": 40.86, "date": "2026-10-18", "found": True},
    )
    assert f1.status_code == 201
    fid1 = f1.get_json()["id"]

    pm1 = client.get("/api/account").get_json()["private_model"]
    assert pm1["total_pins"] == 1
    assert pm1["found_count"] == 1
    assert pm1["empty_count"] == 0
    assert pm1["species_counts"]["edulis"] == 1
    assert pm1["calibration_status"] == "Calibrando con tus hallazgos"
    assert "1 chincheta" in pm1["model_version"]

    f2 = client.post(
        "/api/findings",
        json={"species": "pinophilus", "lon": -3.82, "lat": 40.87, "date": "2026-10-19", "found": True},
    )
    assert f2.status_code == 201
    f3 = client.post(
        "/api/findings",
        json={"species": "aereus", "lon": -3.81, "lat": 40.85, "date": "2026-10-20", "found": False},
    )
    assert f3.status_code == 201

    pm3 = client.get("/api/account").get_json()["private_model"]
    assert pm3["total_pins"] == 3
    assert pm3["found_count"] == 2
    assert pm3["empty_count"] == 1
    assert pm3["species_counts"]["pinophilus"] == 1
    assert pm3["species_counts"]["aereus"] == 1
    assert pm3["calibration_status"] == "Modelo privado activo"
    assert "3 chinchetas" in pm3["model_version"]
    assert len(pm3["recent_pins"]) == 3

    # Delete one finding and verify private model updates immediately
    r_del = client.delete(f"/api/findings/{fid1}")
    assert r_del.status_code == 200
    pm2 = client.get("/api/account").get_json()["private_model"]
    assert pm2["total_pins"] == 2
    assert pm2["found_count"] == 1
    assert pm2["empty_count"] == 1
    assert pm2["calibration_status"] == "Calibrando con tus hallazgos"

    # 7. Permits & QR wallet (2 pre-seeded demo permits + add + delete)
    acc_before_perm = client.get("/api/account").get_json()
    assert len(acc_before_perm["permits"]) == 2
    r_add_perm = client.post(
        "/api/account/permits",
        json={
            "coto_name": "Coto Micológico Montejo",
            "municipality": "Montejo de la Sierra",
            "holder_name": "Elena Montaña",
            "code": "CM-MON-2026-9910",
            "valid_from": "2026-10-01",
            "valid_to": "2026-12-31",
            "daily_quota_kg": 4.0,
            "notes": "Pase de temporada otoño",
        },
    )
    assert r_add_perm.status_code == 201
    perm_json = r_add_perm.get_json()
    created_id = perm_json["permit"]["id"]
    assert len(perm_json["permits"]) == 3
    r_del_perm = client.delete(f"/api/account/permits/{created_id}")
    assert r_del_perm.status_code == 200
    assert len(r_del_perm.get_json()["permits"]) == 2

    # 8. Audit PDF reports auto-saved into Mis informes, downloadable & deletable
    r_pdf_gen = client.post(
        "/api/audit-report",
        json={
            "species": "edulis",
            "month": 10,
            "time_slot": "manana",
            "points": [{"lon": -3.83, "lat": 40.86, "label": "Robledal Lozoya"}],
        },
    )
    assert r_pdf_gen.status_code == 200
    assert r_pdf_gen.data[:4] == b"%PDF"
    rep_id = r_pdf_gen.headers.get("X-Boletaria-Report-Id")
    assert rep_id

    r_reps = client.get("/api/account/reports")
    assert r_reps.status_code == 200
    reps_list = r_reps.get_json()["reports"]
    assert any(r["id"] == rep_id for r in reps_list)

    r_rep_pdf = client.get(f"/api/account/reports/{rep_id}/pdf")
    assert r_rep_pdf.status_code == 200
    assert r_rep_pdf.data[:4] == b"%PDF"

    r_rep_del = client.delete(f"/api/account/reports/{rep_id}")
    assert r_rep_del.status_code == 200
    assert all(r["id"] != rep_id for r in r_rep_del.get_json()["reports"])

    # 9. Optimal calendar endpoint for favorite zone/species (+ Studio deep-links, location & Studio weight sync)
    today_for_oct = date.today()
    oct_year = today_for_oct.year + (1 if today_for_oct.month > 10 else 0)
    last_oct = today_for_oct.year - (0 if today_for_oct.month > 10 else 1)  # an outing cannot be in the future
    oct_14 = f"{last_oct}-10-14"
    oct_16 = f"{last_oct}-10-16"
    r_harv_add = client.post(
        "/api/account/harvests",
        json={
            "date": oct_14,
            "species": "edulis",
            "kg": 2.4,
            "zone": "guadarrama_lozoya",
            "lon": -3.835,
            "lat": 40.865,
            "notes": "Cesta responsable en pinar alto",
        },
    )
    assert r_harv_add.status_code == 201
    harv_json = r_harv_add.get_json()
    harv_id = harv_json["harvest"]["id"]
    assert len(harv_json["harvests"]) == 1
    assert harv_json["harvests"][0]["kg"] == 2.4
    assert harv_json["harvests"][0]["lon"] == -3.835
    assert harv_json["harvests"][0]["lat"] == 40.865

    # Weighted harvest with coordinates must sync a positive pin into /api/findings
    findings_after_harv = client.get("/api/findings").get_json()["items"]
    assert any(
        f["date"] == oct_14 and f["kg"] == 2.4 and f["lon"] == -3.835 and f["lat"] == 40.865
        for f in findings_after_harv
    )

    # Weighted Studio positive pin must sync into /api/account harvests
    r_pin_kg = client.post(
        "/api/findings",
        json={
            "species": "edulis",
            "zone": "guadarrama_lozoya",
            "lon": -3.831,
            "lat": 40.861,
            "date": oct_16,
            "found": True,
            "kg": 1.8,
        },
    )
    assert r_pin_kg.status_code == 201
    pin_kg_json = r_pin_kg.get_json()
    assert pin_kg_json["kg"] == 1.8
    acc_after_pin = client.get("/api/account").get_json()
    assert any(
        h["date"] == oct_16 and h["kg"] == 1.8 and h["lon"] == -3.831 and h["lat"] == 40.861
        for h in acc_after_pin["harvests"]
    )

    past = client.get(f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={last_oct}&month=10").get_json()
    assert abs(past["total_month_kg"] - 4.2) < 0.01
    past_days = {d["day"]: d for d in past["days"]}
    assert past_days[14]["harvests_kg"] == 2.4
    assert past_days[14]["has_find"] is True
    assert past_days[16]["has_find"] is True
    assert past_days[12]["has_find"] is False

    r_cal = client.get(f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={oct_year}&month=10")
    assert r_cal.status_code == 200
    cal_json = r_cal.get_json()
    assert cal_json["month"] == 10
    assert "metric_description" in cal_json
    assert len(cal_json["days"]) == 31
    assert len(cal_json["best_days"]) >= 1
    assert isinstance(cal_json["recommendation"], str) and len(cal_json["recommendation"]) > 10
    assert all(d["rating"] in ("optimo", "favorable", "bajo") for d in cal_json["days"])
    assert all("studio_url" in d and "target_lon" in d and "target_lat" in d and "scenario" in d and "has_find" in d for d in cal_json["days"])
    day14 = next(d for d in cal_json["days"] if d["day"] == 14)

    # Climatology day studio_url -> /api/inspect must match exact calendar suitability_pct
    qs_clim = parse_qs(urlparse(day14["studio_url"]).query)
    assert qs_clim["scenario"][0] == "climatology"
    r_insp_clim = client.get(
        f"/api/inspect?zone={qs_clim['zone'][0]}&species={qs_clim['species'][0]}"
        f"&date={qs_clim['date'][0]}&lon={qs_clim['lon'][0]}&lat={qs_clim['lat'][0]}"
        f"&scenario={qs_clim['scenario'][0]}&live=false"
    )
    assert r_insp_clim.status_code == 200
    insp_clim = r_insp_clim.get_json()
    assert abs(insp_clim["scores"]["final_suitability_pct"] - day14["suitability_pct"]) <= 2.5

    # Forecast day studio_url -> /api/inspect with base_date=today must also match calendar suitability_pct
    today_dt = date.today()
    r_cal_now = client.get(
        f"/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year={today_dt.year}&month={today_dt.month}"
    )
    assert r_cal_now.status_code == 200
    cal_now_json = r_cal_now.get_json()
    fc_day = next(d for d in cal_now_json["days"] if d["is_forecast"])
    qs_fc = parse_qs(urlparse(fc_day["studio_url"]).query)
    r_insp_fc = client.get(
        f"/api/inspect?zone={qs_fc['zone'][0]}&species={qs_fc['species'][0]}"
        f"&date={qs_fc['date'][0]}&lon={qs_fc['lon'][0]}&lat={qs_fc['lat'][0]}"
        f"&scenario={qs_fc['scenario'][0]}&base_date={today_dt.isoformat()}&live=false"
    )
    assert r_insp_fc.status_code == 200
    insp_fc = r_insp_fc.get_json()
    assert abs(insp_fc["scores"]["final_suitability_pct"] - fc_day["suitability_pct"]) <= 0.55

    r_harv_del = client.delete(f"/api/account/harvests/{harv_id}")
    assert r_harv_del.status_code == 200
    assert len(r_harv_del.get_json()["harvests"]) == 1

    # 10. Recolector+ waitlist toggle persists in profile & payload
    r_wl = client.post("/api/account/profile", json={"recolector_waitlist": True})
    assert r_wl.status_code == 200
    wl_json = r_wl.get_json()
    assert wl_json["recolector_waitlist"] is True
    assert wl_json["user"]["recolector_waitlist"] is True


def test_cuenta_studio_ui_and_all_10_avatars(tmp_path):
    client, _, _ = _make_test_client(tmp_path)

    # Editorial /cuenta page
    r_cuenta = client.get("/cuenta")
    assert r_cuenta.status_code == 200
    body_c = r_cuenta.data
    assert b"Beta v0" not in body_c
    assert b"Bolet\xc3\xa1culo" in body_c
    assert b"Bolet\xc3\xa1culo\xc2\xae" not in body_c
    assert b"Bolet\xc3\xa1culo&reg;" not in body_c
    assert b"Espacio Personal" in body_c
    assert b"OpenFold" not in body_c
    assert b"Melloddy" not in body_c
    assert b"GitHub" not in body_c

    # Header & footer rules on /cuenta + 5 tabs
    nav_s = body_c.index(b'<nav class="nav-links">')
    nav_e = body_c.index(b"</nav>", nav_s)
    nav_block = body_c[nav_s:nav_e]
    assert b"/ayuda/modelo" in nav_block
    assert b"/qa" in nav_block
    assert b"/compromiso" in nav_block
    assert b"/negocio" in nav_block
    assert b"Tecnolog\xc3\xada" in nav_block
    assert b"Preguntas frecuentes" in nav_block
    assert b"Nuestro compromiso" in nav_block
    assert b"Inversores" in nav_block
    assert b"/explorador" not in nav_block

    for tab_key in (b"perfil", b"calendario", b"permisos", b"informes", b"imagenes"):
        assert (b'data-cuenta-tab="' + tab_key + b'"') in body_c
    assert b'href="/recolector"' in body_c
    assert b"Recolector+" in body_c
    assert b"cal-found-icon" in body_c
    assert b"harvestMiniMap" in body_c
    assert b"harvestPinPick" in body_c
    assert b"Volver al mapa 3D" not in body_c
    assert b"lg-historical" in body_c
    assert b"cal-legend-box" in body_c
    assert b"Probabilidad:" not in body_c
    assert b"Calendario \xc3\xb3ptimo" not in body_c
    assert b'id="calNote"' not in body_c
    assert b".cal-cell.p-0" in body_c
    assert b".cal-cell.p-90" in body_c
    assert b"tiempo real AEMET + Open-Meteo en los pr" not in body_c
    assert b"junto con sus <strong>Top-3 predicciones</strong>" not in body_c
    assert b"cuentaVisionUploadBtn" in body_c
    assert b"cuentaVisionProgress" in body_c
    assert b"closeImageDetailFootBtn" in body_c
    assert b"permitDocPickBtn" in body_c
    assert b"Dataset de mejora" not in body_c
    for emo in (b"\xf0\x9f\x93\xb7", b"\xf0\x9f\x93\x8e", b"\xf0\x9f\x93\x84", b"\xf0\x9f\x9a\xab"):
        assert emo not in body_c
    assert b"readonly-email-box" in body_c
    assert b"imageDetailModal" in body_c
    assert b"/contacto" in body_c

    ftr_s = body_c.index(b'<footer class="site-footer">')
    ftr_block = body_c[ftr_s:]
    assert b"/compromiso" in ftr_block
    assert b"/explorador" in ftr_block
    assert b"Gu\xc3\xada del Explorador" in ftr_block
    assert b"Mi Espacio Personal" not in ftr_block
    assert b"Aviso legal y seguridad micol" in ftr_block
    assert b"FungiTastic" not in body_c

    # Studio page (/studio and /mapa)
    for studio_route in ("/mapa", "/studio"):
        r_studio = client.get(studio_route)
        assert r_studio.status_code == 200
        body_s = r_studio.data
        assert b"Beta v0" in body_s
        assert b"Bolet\xc3\xa1culo" in body_s
        assert b"studioBrandSplash" in body_s
        assert b"splashDotTarget" in body_s
        assert b"splashDotWiggle" in body_s
        assert b"climatology" in body_s
        assert b"studioAuthGate" in body_s
        assert b"closeAuthGateBtn" in body_s
        assert b"guest-panel-veil" in body_s
        assert b"studio-guest-locked" in body_s
        assert b"headerStudioBtn" in body_s
        assert b"accountChipBtn" in body_s
        assert b"accountModal" in body_s
        assert b"app.js?v=" in body_s
        r_home = client.get("/")
        assert r_home.status_code == 200
        assert b"Proyecci\xc3\xb3n diaria vinculada al punto" not in r_home.data
        assert b"Guadarrama, Rinc\xc3\xb3n y Sierra Oeste" not in r_home.data
        assert b"customZoneCreatorBox" in body_s
        assert b"zoneDropdownBtn" in body_s
        assert b"zoneDropdownFavList" in body_s
        assert b"zone-fav-create-btn" in body_s
        assert b"studio-sidebar-badge" not in body_s
        assert b"4 comarcas \xc2\xb7 Capa privada" not in body_s
        assert b"Ortofoto IGN PNOA (" not in body_s
        assert b"Humedad del Suelo (Downscaled" not in body_s
        assert b"weatherPulseActive" in body_s
        assert b"Estado: Activo" in body_s
        assert b'id="showZones"' not in body_s
        assert b'id="showCotos" checked' not in body_s
        assert b"summaryShortNote" in body_s
        assert b"cuentaCustomZonesList" in body_c
        assert b"calCategory" in body_c
        assert b"calUpdateNotice" in body_c
        assert b"Boletaria Studio Beta v0 &middot; Powered by" not in body_c
        assert b"Comarca favorita" not in body_c
        assert b"Especie favorita" not in body_c
        assert b"Borde (fuente):" not in body_c
        assert b"seg\xc3\xban Bolet\xc3\xa1culo" not in body_c
        assert b">Mis zonas<" in body_c
        assert b"Crealas sobre el mapa 3D o cenital" not in body_c
        assert b"activeLayerLegend" not in body_s
        assert b"sunSkyOverlay" not in body_s
        assert b"splashSketchHand" in body_s
        assert b"splash-i-glyph" in body_s
        assert b"Resumen de la zona seleccionada" not in body_s
        assert b"auditWeightKg" in body_s
        assert b"saveAuditFindingsBtn" in body_s
        assert b'data-preset="all_row"' not in body_s
        assert b"simpleLegendBar" in body_s
        assert b"auditValidationError" in body_s
        assert b"report-mode-active" in body_s
        assert b"modalAvatarGrid" not in body_s
        assert b"view3dModeBar" in body_s
        assert b"map-gps-btn" in body_s
        assert b"prohibited-score-dim" in body_s
        assert b"prohibited-score-pixel" in body_s
        assert b"fc-prohibited-blank" in body_s
        assert b'id="vizOptionsDropdown"' in body_s
        assert b">B\xc3\xa1sica</button>" in body_s
        assert b">Simple</button>" not in body_s
        assert b"/contacto" in body_s
        assert b"/manifest.webmanifest" in body_s
        assert b"apple-touch-icon-180.png" in body_s
        assert b"FungiTastic" not in body_s
        assert b"OpenFold" not in body_s
        assert b"Melloddy" not in body_s
        assert b"GitHub" not in body_s
        for av_url in EXPECTED_AVATAR_URLS:
            assert av_url.encode("utf-8") in body_s
            assert av_url.encode("utf-8") in body_c

    # Verify app.js contains unified regulated coto -> Recolector+, thematic layer legends & Boletáculo Privado
    r_appjs = client.get("/static/app.js")
    assert r_appjs.status_code == 200
    assert b"findMatchingActivePermit" in r_appjs.data
    assert b"legal-unified-card" in r_appjs.data
    assert b"btnAskCotoRecolector" in r_appjs.data
    assert b"btnSavePrivateSetal" in r_appjs.data
    assert b"auditWeightKg" in r_appjs.data
    assert b"LAYER_METADATA" in r_appjs.data
    assert b"buildThematicLayerHeroHtml" in r_appjs.data
    assert b"cotos-prohibited-fill" in r_appjs.data
    assert b"prohibited-score-pixel" in r_appjs.data
    assert b"fc-prohibited-blank" in r_appjs.data
    assert b"${(isProhibitedZone || !isSuitabilityLayer || !breakdownHtml) ? \"\" : `" in r_appjs.data
    for emo in (b"\xf0\x9f\x9a\xab", b"\xf0\x9f\x93\x84", b"\xe2\x9a\xa0"):
        assert emo not in r_appjs.data
    assert b"#${idx + 1}" not in r_appjs.data
    assert b"Pe\xc3\xb1alara" not in r_appjs.data
    assert b"Madrid Centro" not in r_appjs.data

    # Verify all 10 avatar PNG assets exist and serve valid PNG images
    assert len(AVATAR_CATALOG) == 10
    for av in AVATAR_CATALOG:
        r_img = client.get(av["url"])
        assert r_img.status_code == 200, f"Missing avatar {av['url']}"
        assert r_img.data[:4] == b"\x89PNG"
        pil = Image.open(io.BytesIO(r_img.data))
        assert pil.width >= 256 and pil.height >= 256


def test_contact_page_readonly_email_historical_calendar_and_images(tmp_path, vision_answers):
    client, _, _ = _make_test_client(tmp_path)

    # 1) Contact page & POST /api/contact persistence
    r_page = client.get("/contacto")
    assert r_page.status_code == 200
    assert b"Cont\xc3\xa1ctanos" in r_page.data
    assert b"contactForm" in r_page.data
    assert b"help_editorial.css" in r_page.data
    assert b"header_auth.js" in r_page.data
    assert b'rows="12"' in r_page.data
    assert b"ConvNeXt" not in r_page.data

    # 1b) Recolector+ expanded chat textarea & natural scroll layout
    r_rec = client.get("/recolector")
    assert r_rec.status_code == 200
    assert b'<textarea rows="3" class="rec-input" id="rpChatInput"' in r_rec.data
    assert b"max-height: none;" in r_rec.data
    assert b"startRpVisionProgress" in r_rec.data

    # 1c) Permit PDF attachment & retrieval
    fake_pdf = b"%PDF-1.4\n1 0 obj <<>> endobj\ntrailer <<>>\n%%EOF\n"
    r_perm_pdf = client.post(
        "/api/account/permits",
        data={
            "coto_name": "Coto Rascafría PDF",
            "municipality": "Rascafría",
            "code": "CM-RAS-2026-9999",
            "document": (io.BytesIO(fake_pdf), "licencia_rascafria.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert r_perm_pdf.status_code == 201
    perm_obj = r_perm_pdf.get_json()["permit"]
    assert perm_obj["has_document"] is True
    assert perm_obj["document_mime"] == "application/pdf"
    assert perm_obj["ocr_status"] == "pending_ocr"
    r_doc = client.get(perm_obj["document_url"])
    assert r_doc.status_code == 200
    assert r_doc.mimetype == "application/pdf"
    assert r_doc.data == fake_pdf
    # Cleanup deletes PDF cleanly
    r_del_p = client.delete(f"/api/account/permits/{perm_obj['id']}")
    assert r_del_p.status_code == 200
    assert client.get(perm_obj["document_url"]).status_code == 404

    r_post = client.post(
        "/api/contact",
        json={
            "name": "Laura Montes",
            "email": "laura.montes@gmail.com",
            "topic": "coto_prohibido",
            "subject": "Error de delimitación en Parque Nacional",
            "message": "Esta parcela corresponde a monte libre municipal y aparece bloqueada.",
            "metadata": {"zona": "Lozoya–Morcuera", "lat": "40.89120", "lon": "-3.86110"},
        },
    )
    assert r_post.status_code == 201
    c_data = r_post.get_json()
    assert c_data["status"] == "ok"
    assert c_data["ticket_id"].startswith("cnt-")

    # 2) Email immutability after registration
    r_reg = client.post(
        "/api/account/register",
        json={"name": "Laura", "email": "laura.montes@gmail.com"},
    )
    assert r_reg.status_code == 201
    r_upd = client.post(
        "/api/account/profile",
        json={"name": "Laura M.", "email": "otro.correo@gmail.com"},
    )
    assert r_upd.status_code == 200
    u_after = r_upd.get_json()["user"]
    assert u_after["name"] == "Laura M."
    assert u_after["email"] == "laura.montes@gmail.com"

    # 3) Calendar marks days > +10d with is_historical = True & uses >=70% threshold for optimo
    from boletus_madrid.api.server import _calendar_rating
    assert _calendar_rating(69.9) == "favorable"
    assert _calendar_rating(70.0) == "optimo"
    assert _calendar_rating(34.9) == "bajo"

    r_cal = client.get("/api/account/calendar?zone=guadarrama_lozoya&species=edulis&year=2027&month=10")
    assert r_cal.status_code == 200
    cal_data = r_cal.get_json()
    assert len(cal_data["days"]) == 31
    assert all(d["is_historical"] is True for d in cal_data["days"])
    for d in cal_data["days"]:
        if d["suitability_pct"] >= 70.0:
            assert d["rating"] == "optimo"
        elif d["suitability_pct"] >= 35.0:
            assert d["rating"] == "favorable"
        else:
            assert d["rating"] == "bajo"
    assert "serie hist" in cal_data["recommendation"].lower() or "hist" in cal_data["recommendation"].lower()

    # 3b) Top 5 summary sectors & Top 5 per-comarca improving sectors
    r_sum = client.get("/api/summary?zone=guadarrama_lozoya&species=edulis&date=2026-10-18&scenario=autumn_bloom")
    assert r_sum.status_code == 200
    assert len(r_sum.get_json()["top_sectors"]) <= 5

    r_imp = client.get("/api/improving_sectors?zone=guadarrama_lozoya&species=edulis&date=2026-10-18&scenario=autumn_bloom&days=10&top_n=5")
    assert r_imp.status_code == 200
    imp_data = r_imp.get_json()
    assert len(imp_data["sectors"]) <= 5

    # 3c) Forecast hides point_suitability_pct on prohibited point (Parque Nacional)
    r_fc_prohib = client.get(
        "/api/forecast?zone=guadarrama_lozoya&species=edulis&date=2026-10-18&scenario=autumn_bloom&days=5&lon=-3.915&lat=40.845"
    )
    assert r_fc_prohib.status_code == 200
    fc_p = r_fc_prohib.get_json()
    if fc_p.get("point_prohibited"):
        assert all("point_suitability_pct" not in d for d in fc_p["days"])

    # 4) Vision upload persists image into account gallery + serves file + supports delete
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), color=(135, 92, 54)).save(buf, format="JPEG")
    r_vis = client.post(
        "/api/recolector/vision",
        data={
            "file": (io.BytesIO(buf.getvalue()), "boletus_prueba.jpg"),
            "zone": "guadarrama_lozoya",
            "species": "edulis",
        },
        content_type="multipart/form-data",
    )
    assert r_vis.status_code == 200
    vis = r_vis.get_json()
    assert vis["saved_image_id"].startswith("img-")
    assert vis["model_name"]
    assert vis["model_version"]
    assert vis["training_pool"] is False  # nobody asked for permission

    r_imgs = client.get("/api/account/images")
    assert r_imgs.status_code == 200
    imgs = r_imgs.get_json()["vision_images"]
    assert len(imgs) == 1
    assert imgs[0]["id"] == vis["saved_image_id"]
    assert len(imgs[0]["top_candidates"]) == 3
    assert imgs[0]["training_pool"] is False

    r_file = client.get(imgs[0]["image_url"])
    assert r_file.status_code == 200
    assert r_file.mimetype == "image/jpeg"
    assert len(r_file.data) > 100

    r_del = client.delete(f"/api/account/images/{imgs[0]['id']}")
    assert r_del.status_code == 200
    assert r_del.get_json()["vision_images"] == []


def test_custom_circular_favorite_zones_end_to_end(tmp_path):
    client, _, _ = _make_test_client(tmp_path)

    # Check HTML includes custom zones hooks across Studio, Cuenta, Recolector+
    for route, marker in (
        ("/studio", b"customZoneCreatorBox"),
        ("/cuenta", b"profileCustomZonesGroup"),
        ("/recolector", b"rpCustomZonesGroup"),
    ):
        resp_html = client.get(route)
        assert resp_html.status_code == 200
        assert marker in resp_html.data

    # Sign in and pick a real point inside Valle del Lozoya
    r_login = client.post(
        "/api/account/login",
        json={"email": "circulo@gmail.com", "name": "Círculo Tester"},
    )
    assert r_login.status_code == 200

    r_sum_base = client.get("/api/summary?zone=guadarrama_lozoya&species=edulis&date=2026-10-18&scenario=autumn_bloom")
    assert r_sum_base.status_code == 200
    sec0 = r_sum_base.get_json()["top_sectors"][0]
    c_lon, c_lat = float(sec0["lon"]), float(sec0["lat"])

    # Create circular favorite zone and mark it as favorite_zone
    r_create = client.post(
        "/api/account/custom-zones",
        json={
            "name": "Pinar Sur Morcuera",
            "center_lon": c_lon,
            "center_lat": c_lat,
            "radius_km": 1.75,
            "set_favorite": True,
        },
    )
    assert r_create.status_code == 201
    created_payload = r_create.get_json()
    cz = created_payload["custom_zone"]
    cz_id = cz["id"]
    assert cz_id.startswith("cz-")
    assert cz["base_zone_id"] == "guadarrama_lozoya"
    assert abs(float(cz["radius_km"]) - 1.75) < 1e-6
    assert created_payload["user"]["favorite_zone"] == cz_id
    assert any(item["id"] == cz_id for item in created_payload["custom_zones"])

    # List endpoint & profile endpoint compatibility
    r_list = client.get("/api/account/custom-zones")
    assert r_list.status_code == 200
    assert any(item["id"] == cz_id for item in r_list.get_json()["custom_zones"])

    # Calendar scoped to custom zone
    r_cal = client.get(f"/api/account/calendar?zone={cz_id}&species=edulis&year=2026&month=10&live=false")
    assert r_cal.status_code == 200
    cal = r_cal.get_json()
    assert cal["zone_id"] == cz_id
    assert cal["custom_zone"]["id"] == cz_id
    assert len(cal["days"]) == 31
    assert any(f"zone={cz_id}" in (d.get("studio_url") or "") for d in cal["days"])

    # Summary, forecast, improving sectors scoped to custom zone
    r_sum_cz = client.get(f"/api/summary?zone={cz_id}&species=edulis&date=2026-10-18&scenario=autumn_bloom")
    assert r_sum_cz.status_code == 200
    sum_cz = r_sum_cz.get_json()
    assert sum_cz["custom_zone"]["id"] == cz_id
    assert sum_cz["zone_name"] == "Pinar Sur Morcuera"
    assert sum_cz["stats"]["optimal_harvestable_ha"] <= r_sum_base.get_json()["stats"]["optimal_harvestable_ha"] + 1e-6

    r_insp_cz = client.get(
        f"/api/inspect?zone={cz_id}&lon={c_lon}&lat={c_lat}&species=edulis&date=2026-10-18&scenario=autumn_bloom"
    )
    assert r_insp_cz.status_code == 200
    assert r_insp_cz.get_json()["in_bounds"] is True

    r_fc_cz = client.get(f"/api/forecast?zone={cz_id}&species=edulis&date=2026-10-18&scenario=autumn_bloom&days=5")
    assert r_fc_cz.status_code == 200
    assert len(r_fc_cz.get_json()["days"]) == 6

    r_imp_cz = client.get(f"/api/improving_sectors?zone={cz_id}&species=edulis&date=2026-10-18&scenario=autumn_bloom&days=10&top_n=5")
    assert r_imp_cz.status_code == 200
    assert r_imp_cz.get_json()["zone_id"] == cz_id

    # Recolector+ status & chat resolve cz-...
    r_st = client.get("/api/recolector/status")
    assert r_st.status_code == 200
    st = r_st.get_json()
    assert st["favorite_zone"] == cz_id
    assert any(item["id"] == cz_id for item in st["custom_zones"])

    r_chat = client.post(
        "/api/recolector/chat",
        json={
            "message": "¿Cómo ves mi zona favorita hoy?",
            "zone": cz_id,
            "species": "edulis",
            "date": "2026-10-18",
            "scenario": "autumn_bloom",
        },
    )
    assert r_chat.status_code == 200
    assert r_chat.get_json()["reply"]

    # Deleting custom zone falls back cleanly to its base comarca
    r_del_cz = client.delete(f"/api/account/custom-zones/{cz_id}")
    assert r_del_cz.status_code == 200
    del_payload = r_del_cz.get_json()
    assert del_payload["custom_zones"] == []
    assert del_payload["user"]["favorite_zone"] == "guadarrama_lozoya"


def test_calendar_forecast_drift_enriched_fields_and_no_aemet_leak(tmp_path, monkeypatch):
    from datetime import date, timedelta

    cfg = load_pilot_config()
    cfg.resolution_m = 200.0
    pilot_dir = tmp_path / "pilot_cal_drift"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    today = date.today()
    today_iso = today.isoformat()
    t1_iso = (today + timedelta(days=1)).isoformat()
    t2_iso = (today + timedelta(days=2)).isoformat()
    issued_prev = (today - timedelta(days=3)).isoformat()

    # Simulate Cloud Run API replica: no local divergence cache, live forecast active,
    # today's confidence bands hydrated from daily sync, and prior snapshots in history.
    fake_fc_days = [
        {"date": today_iso, "precip_mm": 4.0, "soil_temp_c": 12.0, "temp_min_c": 6.0},
        {"date": t1_iso, "precip_mm": 6.0, "soil_temp_c": 12.0, "temp_min_c": 6.0},
        {"date": t2_iso, "precip_mm": 2.0, "soil_temp_c": 12.0, "temp_min_c": 6.0},
    ]
    monkeypatch.setattr(
        engine,
        "forecast_evolution",
        lambda **kw: {
            "zone_name": cfg.name,
            "species_name": "Boletus edulis",
            "weather_source": "live_openmeteo",
            "days": fake_fc_days,
        },
    )
    monkeypatch.setattr(engine._weather_store, "is_divergence_cache_fresh", lambda *a, **kw: False)
    monkeypatch.setattr(engine._weather_store, "has_forecast_snapshot_today", lambda *a, **kw: True)
    monkeypatch.setattr(
        engine._weather_store,
        "load_today_calendar_confidence",
        lambda **kw: {t1_iso: {"uncertainty_pct": 5.5, "confidence_level": "media"}},
        raising=False,
    )
    monkeypatch.setattr(engine._weather_store, "upsert_calendar_forecasts", lambda *a, **kw: 0)
    monkeypatch.setattr(
        engine._weather_store,
        "load_calendar_forecast_history",
        lambda *a, **kw: {
            today_iso: [
                {"issued_date": issued_prev, "suitability_pct": 10.0, "uncertainty_pct": 6.0, "confidence_level": "media"},
                {"issued_date": today_iso, "suitability_pct": 25.0, "uncertainty_pct": 0.0, "confidence_level": "alta"},
            ],
            t1_iso: [
                {"issued_date": issued_prev, "suitability_pct": 20.0, "uncertainty_pct": 7.0, "confidence_level": "media"},
                {"issued_date": today_iso, "suitability_pct": 30.0, "uncertainty_pct": 5.5, "confidence_level": "media"},
            ],
            t2_iso: [
                {"issued_date": today_iso, "suitability_pct": 28.0, "uncertainty_pct": 4.0, "confidence_level": "alta"},
            ],
        },
    )

    app = create_app(engine=engine, account_path=tmp_path / "account_cal_drift.json")
    client = app.test_client()

    # 1) Live month: verify enriched forecast_drift fields + Cloud Run confidence hydration
    r_live = client.get(f"/api/account/calendar?species=edulis&year={today.year}&month={today.month}&live=true")
    assert r_live.status_code == 200
    cal_live = r_live.get_json()
    drift = cal_live["forecast_drift"]
    assert drift["available"] is True
    assert drift["model_version"]
    by_target = {t["target_date"]: t for t in drift["targets"]}
    assert today_iso in by_target
    t0 = by_target[today_iso]
    assert t0["delta_pct"] == 15.0
    assert t0["delta_span_days"] == 3
    assert t0["trend"] == "subiendo"
    assert isinstance(t0["off_season"], bool)
    assert t0["model_version"] == drift["model_version"]
    pts0 = {p["issued_date"]: p for p in t0["points"]}
    assert pts0[issued_prev]["lead_days"] == 3
    assert pts0[issued_prev]["is_observed_anchor"] is False
    assert pts0[today_iso]["lead_days"] == 0
    assert pts0[today_iso]["is_observed_anchor"] is True

    t1_dt = today + timedelta(days=1)
    if t1_iso not in by_target:
        r_next = client.get(f"/api/account/calendar?species=edulis&year={t1_dt.year}&month={t1_dt.month}&live=true")
        assert r_next.status_code == 200
        by_target.update({t["target_date"]: t for t in r_next.get_json()["forecast_drift"]["targets"]})
    # Hydrated from load_today_calendar_confidence despite missing local divergence cache
    assert by_target[t1_iso]["uncertainty_pct"] == 5.5
    assert by_target[t1_iso]["confidence_level"] == "media"
    assert by_target[t2_iso]["delta_pct"] is None
    assert by_target[t2_iso]["trend"] == "sin_historial"

    # 2) Future historical month: recommendation must never leak vendor name "AEMET"
    future_year = today.year + 1
    r_hist = client.get(f"/api/account/calendar?species=edulis&year={future_year}&month=10&live=false")
    assert r_hist.status_code == 200
    assert "AEMET" not in r_hist.get_json()["recommendation"]

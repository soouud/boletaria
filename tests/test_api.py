import io
from PIL import Image

from boletus_madrid.api.server import create_app
from boletus_madrid.auth import AuthStore
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore


def test_flask_api_and_tiles(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    app = create_app(engine=engine, account_path=tmp_path / "account.json")
    client = app.test_client()

    def _assert_header_and_footer(resp_bytes: bytes):
        nav_start = resp_bytes.index(b'<nav class="nav-links">')
        nav_end = resp_bytes.index(b"</nav>", nav_start)
        nav_block = resp_bytes[nav_start:nav_end]
        assert b"/ayuda/modelo" in nav_block
        assert b"/qa" in nav_block
        assert b"/compromiso" in nav_block
        assert b"/negocio" in nav_block
        assert b"Tecnolog\xc3\xada" in nav_block
        assert b"Preguntas frecuentes" in nav_block
        assert b"Nuestro compromiso" in nav_block
        assert b"Inversores" in nav_block
        assert b"/ayuda/especies" not in nav_block
        assert b"/explorador" not in nav_block
        assert b">Recorrido 3D<" not in nav_block

        hdr_end = resp_bytes.index(b"</header>", nav_end)
        hdr_right = resp_bytes[nav_end:hdr_end]
        assert b"headerAccountBtn" in hdr_right
        assert b"Boletaria Studio" in hdr_right

        ftr_start = resp_bytes.index(b'<footer class="site-footer">')
        ftr_block = resp_bytes[ftr_start:]
        assert b"/compromiso" in ftr_block
        assert b"/explorador" in ftr_block
        assert b"Gu\xc3\xada del Explorador" in ftr_block
        assert b"Mi Espacio Personal" not in ftr_block
        assert b"Aviso legal y seguridad micol" in ftr_block
        assert b"FungiTastic" not in resp_bytes
        assert b"ConvNeXt" not in resp_bytes

    r_root = client.get("/")
    assert r_root.status_code == 200
    assert b"Boletar" in r_root.data
    assert b"Boletaria Studio" in r_root.data
    assert b"CazaBoletus" not in r_root.data
    assert b"boletus_familia_montana.png" in r_root.data
    _assert_header_and_footer(r_root.data)

    r_studio = client.get("/studio")
    assert r_studio.status_code == 200
    assert b"Boletaria Studio" in r_studio.data

    r_mapa = client.get("/mapa")
    assert r_mapa.status_code == 200
    assert b"Boletaria Studio" in r_mapa.data
    assert b"Rascafr" in r_mapa.data
    assert b"showContours" in r_mapa.data
    nav_m_s = r_mapa.data.index(b'<nav class="nav-links">')
    nav_m_e = r_mapa.data.index(b"</nav>", nav_m_s)
    nav_m_block = r_mapa.data[nav_m_s:nav_m_e]
    assert b"Tecnolog\xc3\xada" in nav_m_block
    assert b"Preguntas frecuentes" in nav_m_block
    assert b"Nuestro compromiso" in nav_m_block
    assert b"Inversores" in nav_m_block
    assert b"/ayuda/especies" not in nav_m_block
    assert b"/explorador" not in nav_m_block
    assert b"/explorador" in r_mapa.data
    assert b"/compromiso" in r_mapa.data
    assert b"maplibre-gl" in r_mapa.data
    assert b"Vista Global" not in r_mapa.data
    assert b"tourDontShowCheck" in r_mapa.data
    assert b"boletus_profesor.png" in r_mapa.data
    assert b"showCotos" in r_mapa.data
    assert b"focusZonesOnly" in r_mapa.data
    assert b"pnoa_clean" in r_mapa.data
    assert b"panelTabs" in r_mapa.data
    assert b"exploreTabPane" in r_mapa.data
    assert b"reportTabPane" in r_mapa.data
    assert b"auditScenario" not in r_mapa.data
    assert b"auditMonth" in r_mapa.data
    assert b"auditTimeSlot" in r_mapa.data
    assert b"auditSection" in r_mapa.data
    assert b"toggleAuditBtn" in r_mapa.data
    assert b"generateAuditPdfBtn" in r_mapa.data
    assert b"studioModeToggle" in r_mapa.data
    assert b"studio-mode-simple" in r_mapa.data
    assert b"topSectorsTitle" in r_mapa.data
    assert b"topSectorsSubtitle" in r_mapa.data

    r_cotos = client.get("/api/cotos")
    assert r_cotos.status_code == 200
    cotos_json = r_cotos.get_json()
    assert cotos_json["type"] == "FeatureCollection"
    coto_kinds = {f["properties"]["kind"] for f in cotos_json["features"]}
    assert "coto" in coto_kinds and "prohibited" in coto_kinds

    r_contours = client.get("/api/contours")
    assert r_contours.status_code == 200
    contours_json = r_contours.get_json()
    assert contours_json["type"] == "FeatureCollection"
    assert len(contours_json["features"]) > 0
    contour_types = {f["geometry"]["type"] for f in contours_json["features"]}
    assert "LineString" in contour_types

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.get_json()["status"] == "ok"

    r_help = client.get("/ayuda")
    assert r_help.status_code == 200
    assert b"Boletaria Studio" in r_help.data
    assert b"Rascafr" in r_help.data
    assert b"idoneidad-vs-probabilidad" in r_help.data
    assert b"84 % de potencial" in r_help.data
    _assert_header_and_footer(r_help.data)

    for explorer_path in ("/explorador", "/ayuda/especies", "/ayuda/hospedadores"):
        r_exp = client.get(explorer_path)
        assert r_exp.status_code == 200
        assert b"Gu\xc3\xada del Explorador" in r_exp.data
        assert b"explorer-tabs" in r_exp.data
        assert b"Boletus pinophilus" in r_exp.data
        assert b"boletus_montana.png" in r_exp.data
        _assert_header_and_footer(r_exp.data)
        # Vision let 16 of 585 dangerous or bitter mushrooms through as edible: never say it rules them out
        assert "100 % de las especies" not in r_exp.get_data(as_text=True) and b"descartado" not in r_exp.data
        assert "no reconoce las Amanitas mortales" in r_exp.get_data(as_text=True)
        assert b"Rubroboletus satanas" in r_exp.data
        for host_id in (
            b'id="pino-silvestre"',
            b'id="roble-melojo"',
            b'id="haya"',
            b'id="castano"',
            b'id="encina"',
            b'id="jara-pringosa"',
            b'id="matriz-hospedadores"',
        ):
            assert host_id in r_exp.data
        for binomial in (
            b"Pinus sylvestris",
            b"Quercus pyrenaica",
            b"Fagus sylvatica",
            b"Castanea sativa",
            b"Quercus ilex",
            b"Cistus ladanifer",
        ):
            assert binomial in r_exp.data

    r_css = client.get("/static/help_editorial.css")
    assert r_css.status_code == 200
    assert b"font-size: 32px;" in r_css.data

    r_spy = client.get("/static/toc_scrollspy.js")
    assert r_spy.status_code == 200
    assert b"aria-current" in r_spy.data

    r_comp = client.get("/compromiso")
    assert r_comp.status_code == 200
    _assert_header_and_footer(r_comp.data)
    assert b"compromiso_micelio_sketch.jpg" in r_comp.data
    assert b"boletaria_compromiso_sostenibilidad.pdf" in r_comp.data
    assert b"sostenib" in r_comp.data.lower()
    assert b"micelio" in r_comp.data.lower()
    assert b"/ayuda/boletaculo-privado" in r_comp.data
    assert b"gamificaci" in r_comp.data
    assert b"OpenFold" not in r_comp.data
    assert b"compromiso_sim.js" in r_comp.data
    assert b"simChartSvg" in r_comp.data

    r_sim_js = client.get("/static/compromiso_sim.js")
    assert r_sim_js.status_code == 200
    assert b"simulateScenario" in r_sim_js.data

    r_tut = client.get("/tutoriales")
    assert r_tut.status_code == 301
    assert r_tut.headers.get("Location", "").endswith("/ayuda")

    r_tut_html = client.get("/tutoriales.html")
    assert r_tut_html.status_code == 301
    assert r_tut_html.headers.get("Location", "").endswith("/ayuda")

    # Confidential routes & docs MUST return 403 for anonymous visitors
    r_mod_anon = client.get("/ayuda/modelo")
    assert r_mod_anon.status_code == 403
    assert b"Acceso restringido" in r_mod_anon.data
    assert b"/login?next=/ayuda/modelo" in r_mod_anon.data
    assert b'href="/"' in r_mod_anon.data

    r_neg_anon = client.get("/negocio")
    assert r_neg_anon.status_code == 403
    assert b"Acceso restringido" in r_neg_anon.data
    assert b"/login?next=/negocio" in r_neg_anon.data

    for conf_pdf in (
        "/static/docs/boletaria_dosier_tecnologia.pdf",
        "/static/docs/boletaria_plan_negocio.pdf",
    ):
        assert client.get(conf_pdf).status_code == 403

    # Public sustainability PDF stays accessible to everyone
    r_pub_pdf = client.get("/static/docs/boletaria_compromiso_sostenibilidad.pdf")
    assert r_pub_pdf.status_code == 200
    assert r_pub_pdf.data[:4] == b"%PDF"

    # Login routes serve login.html
    for login_path in ("/login", "/acceso"):
        r_login_page = client.get(login_path)
        assert r_login_page.status_code == 200
        assert b"Boletar" in r_login_page.data

    # Public registration without invite code is blocked (403)
    r_reg_blocked = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "visitante@boletaria.es", "password": "password123", "name": "Visitante"},
    )
    assert r_reg_blocked.status_code == 403

    # Non-allowlisted invited user can register, and STILL receives 403 on confidential pages & PDFs
    import os
    os.environ["BOLETARIA_INVITE_CODES"] = "INV-TEST-2027"
    r_reg_guest = client.post(
        "/api/auth/register",
        json={"adult": True,
            "email": "visitante@boletaria.es",
            "password": "password123",
            "name": "Visitante",
            "invite_code": "INV-TEST-2027",
        },
    )
    assert r_reg_guest.status_code == 201
    guest_tok = r_reg_guest.get_json()["access_token"]
    assert client.get("/ayuda/modelo", headers={"Authorization": f"Bearer {guest_tok}"}).status_code == 403
    assert client.get("/negocio", headers={"Authorization": f"Bearer {guest_tok}"}).status_code == 403
    assert client.get("/static/docs/boletaria_plan_negocio.pdf", headers={"Authorization": f"Bearer {guest_tok}"}).status_code == 403

    # Allowlisted user (default acorrochanon@gmail.com) gets full access via JWT cookie & Bearer header
    r_reg_priv = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "acorrochanon@gmail.com", "password": "password123", "name": "Admin Boletaria"},
    )
    assert r_reg_priv.status_code == 201
    priv_tok = r_reg_priv.get_json()["access_token"]
    assert r_reg_priv.get_json()["access"]["can_view_investors"] is True
    assert r_reg_priv.get_json()["access"]["can_view_technology"] is True

    r_mod_help = client.get("/ayuda/modelo")
    assert r_mod_help.status_code == 200
    assert b"preguntas-frecuentes" not in r_mod_help.data
    _assert_header_and_footer(r_mod_help.data)
    assert b"boletus_brujula_tecnologia.png" in r_mod_help.data

    for guide_path, marker in (
        ("/ayuda/boletaculo-privado", b"sim-metrics-strip"),
        ("/ayuda/microclima-3d", b"footer-grid"),
        ("/ayuda/evolucion-10-dias", b"footer-grid"),
    ):
        r_guide = client.get(guide_path)
        assert r_guide.status_code == 200
        assert marker in r_guide.data
        _assert_header_and_footer(r_guide.data)
    assert b"Validaci\xc3\xb3n cient\xc3\xadfica LOYO y ablaci\xc3\xb3n variable por variable" not in r_mod_help.data
    assert b"0,792" not in r_mod_help.data
    assert b"ROC-AUC" not in r_mod_help.data
    assert b"evo-timeline" not in r_mod_help.data
    assert b"/ayuda/boletaculo-privado" in r_mod_help.data
    assert b"Bolet\xc3\xa1culo&reg;" in r_mod_help.data
    assert b"Boletaria Studio" in r_mod_help.data
    assert b"Boletaria research group" in r_mod_help.data
    assert b"<table" not in r_mod_help.data
    assert b"benchmark-modelos" not in r_mod_help.data
    assert b"Random Forest" not in r_mod_help.data
    assert b"OpenFold" not in r_mod_help.data
    assert b"Melloddy" not in r_mod_help.data
    assert b"GitHub" not in r_mod_help.data
    assert b"open-core" not in r_mod_help.data.lower()
    assert b"FungiTastic" not in r_mod_help.data
    assert b"WeatherNext 3" not in r_mod_help.data
    assert b"AEMET" not in r_mod_help.data
    assert b"ERA5" not in r_mod_help.data
    assert b"LiDAR" not in r_mod_help.data
    assert b"formula-box" not in r_mod_help.data
    assert b"Google Maps" not in r_mod_help.data
    assert b"envenenamiento" not in r_mod_help.data
    assert b"Laboratorio 1" not in r_mod_help.data
    assert b"boletaria_dosier_tecnologia.pdf" in r_mod_help.data
    assert b"boletaria_paper_" not in r_mod_help.data
    assert b"Recolector+" in r_mod_help.data
    assert b"<code>Recolector+</code>" not in r_mod_help.data
    assert b"uso interno" in r_mod_help.data.lower()

    r_qa = client.get("/qa")
    assert r_qa.status_code == 200
    assert b"preguntas-frecuentes" in r_qa.data
    _assert_header_and_footer(r_qa.data)
    assert b"Cartograf\xc3\xada micol\xc3\xb3gica de precisi\xc3\xb3n en monta\xc3\xb1a" not in r_qa.data
    assert b"Por qu\xc3\xa9 se llama" in r_qa.data
    assert "no reconoce las Amanitas mortales" in r_qa.get_data(as_text=True)
    assert b"boletaria_cesta_qa.png" in r_qa.data
    assert b'<details class="qa-item" open' not in r_qa.data
    assert b"Instrucciones de uso" in r_qa.data
    assert b"envenenamiento" not in r_qa.data
    assert "Aprende reglas, nunca lugares" in r_qa.get_data(as_text=True)
    assert b"WeatherNext 3" not in r_qa.data
    assert b"AEMET" not in r_qa.data
    assert b"MDT05" not in r_qa.data
    assert b"MFE25" not in r_qa.data
    assert b"SAIH" not in r_qa.data
    assert b"DP-FedAvg" not in r_qa.data
    assert "No es la probabilidad de encontrar setas" in r_qa.get_data(as_text=True)
    assert b"Sporas.io" not in r_qa.data
    assert b"Random Forest" not in r_qa.data
    assert b"OpenFold" not in r_qa.data
    assert b"Melloddy" not in r_qa.data
    assert b"GitHub" not in r_qa.data
    assert b"federad" not in r_qa.data
    assert b"Bolet\xc3\xa1culo&reg;" in r_qa.data
    assert b"Recolector+" in r_qa.data
    assert b"<code>Recolector+</code>" not in r_qa.data
    assert b"boletaria_dosier_tecnologia.pdf" not in r_qa.data
    assert b"auditor" not in r_qa.data.lower()
    assert b"marketplace" not in r_qa.data.lower()
    assert b"restaurante" not in r_qa.data.lower()
    assert b"50 consultas" in r_qa.data

    for img_url in (
        "/static/images/boletus_cientifico.png",
        "/static/images/boletus_montana.png",
        "/static/images/boletaria_cesta_qa.png",
        "/static/images/boletus_familia_montana.png",
        "/static/images/boletus_compromiso.png",
        "/static/images/boletus_profesor.png",
        "/static/images/boletaculo_v00.png",
        "/static/images/boletaculo_v01.png",
        "/static/images/boletaculo_v02.png",
        "/static/images/boletaculo_v03.png",
        "/static/images/boletaculo_v04.png",
        "/static/images/boletaculo_v10.png",
    ):
        r_img = client.get(img_url)
        assert r_img.status_code == 200
        assert r_img.data[:4] == b"\x89PNG"
        pil_img = Image.open(io.BytesIO(r_img.data))
        assert pil_img.mode == "RGBA"
        assert pil_img.getpixel((0, 0))[3] == 0

    r_neg = client.get("/negocio", headers={"Authorization": f"Bearer {priv_tok}"})
    assert r_neg.status_code == 200
    _assert_header_and_footer(r_neg.data)
    assert b"boletaria_app_renders.png" not in r_neg.data
    assert b"marketplace" not in r_neg.data.lower()
    assert b"restaurante" not in r_neg.data.lower()
    assert b"Bolet\xc3\xa1culo&reg;" in r_neg.data
    assert b"Boletaria Studio" in r_neg.data
    assert b"<code>Recolector+</code>" not in r_neg.data
    assert b"v0.0" not in r_neg.data
    assert b"v0.4" not in r_neg.data
    assert b"v1.0" not in r_neg.data
    assert b"OpenFold" not in r_neg.data
    assert b"Melloddy" not in r_neg.data
    assert b"envenenamiento" not in r_neg.data
    assert b"GitHub" not in r_neg.data
    assert b"Recolector+" in r_neg.data
    assert b"Chat LLM" not in r_neg.data
    assert b"Asistente LLM" not in r_neg.data

    r_mockup = client.get("/static/images/mockups/boletaria_app_renders.png")
    assert r_mockup.status_code == 200
    assert r_mockup.data[:4] == b"\x89PNG"

    for pdf_url in (
        "/static/docs/boletaria_dosier_tecnologia.pdf",
        "/static/docs/boletaria_compromiso_sostenibilidad.pdf",
    ):
        r_pdf = client.get(pdf_url)
        assert r_pdf.status_code == 200
        assert r_pdf.data[:4] == b"%PDF"
    assert client.get("/static/docs/boletaria_plan_negocio.pdf").status_code == 404

    r_sum = client.get("/api/summary?species=pinophilus&scenario=autumn_bloom&date=2026-10-18")
    assert r_sum.status_code == 200
    sum_json = r_sum.get_json()
    assert sum_json["species"] == "pinophilus"
    assert sum_json["stats"]["max_suitability_pct"] > 0.0
    for sec in sum_json.get("top_sectors", []):
        assert "point_suitability_pct" in sec
        r_sec_insp = client.get(
            f"/api/inspect?lon={sec['lon']}&lat={sec['lat']}&species=pinophilus&scenario=autumn_bloom&date=2026-10-18"
        )
        assert r_sec_insp.status_code == 200
        sec_insp = r_sec_insp.get_json()
        assert sec_insp["in_bounds"] is True
        assert sec["point_suitability_pct"] == sec_insp["scores"]["final_suitability_pct"]

    r_insp = client.get("/api/inspect?lon=-3.83&lat=40.86&species=edulis&hour=14.0")
    assert r_insp.status_code == 200
    insp = r_insp.get_json()
    assert insp["in_bounds"] is True
    assert "limiting_factor" in insp["scores"]
    assert "terrain" in insp and "microclimate" in insp and "legal" in insp
    if insp["legal"]["zone_id"] in (0, 1):
        assert insp["legal"]["permit_url"].startswith("https://")

    # Out-of-bounds click (e.g. Madrid Centro) must return distance to active pilot zone
    r_out = client.get("/api/inspect?lon=-3.7038&lat=40.4168&species=edulis")
    assert r_out.status_code == 200
    out_json = r_out.get_json()
    assert out_json["in_bounds"] is False
    assert out_json["distance_km"] > 35.0
    assert "nearest_zone" in out_json

    # Zones GeoJSON endpoint
    r_zones = client.get("/api/zones")
    assert r_zones.status_code == 200
    zones_json = r_zones.get_json()
    assert zones_json["type"] == "FeatureCollection"
    statuses = [f["properties"]["status"] for f in zones_json["features"]]
    assert "active" in statuses and "planned" in statuses

    r_ws = client.get("/api/weather_status")
    assert r_ws.status_code == 200
    ws_json = r_ws.get_json()
    assert "aemet_configured" in ws_json
    assert ws_json["open_meteo_available"] is True

    r_fc = client.get("/api/forecast?species=edulis&scenario=autumn_bloom&days=10&lon=-3.83&lat=40.86")
    assert r_fc.status_code == 200
    fc_json = r_fc.get_json()
    assert len(fc_json["days"]) == 11
    assert fc_json["days"][0]["day_offset"] == 0
    assert fc_json["days"][-1]["day_offset"] == 10
    assert "point_suitability_pct" in fc_json["days"][0]
    assert fc_json["peak_day"] is not None
    assert isinstance(fc_json["trend_label"], str)

    r_imp = client.get("/api/improving_sectors?species=edulis&scenario=dry_windy&days=10")
    assert r_imp.status_code == 200
    imp_json = r_imp.get_json()
    assert imp_json["mode"] in ("improving", "best_resilient")
    assert isinstance(imp_json["sectors"], list)

    # Verify Terrain-RGB 3D tile and suitability RGBA tile render valid 256x256 PNGs
    r_dem = client.get("/tiles/terrain/11/1002/770.png")
    assert r_dem.status_code == 200
    img_dem = Image.open(io.BytesIO(r_dem.data))
    assert img_dem.size == (256, 256)
    assert img_dem.mode == "RGB"

    r_suit = client.get("/tiles/layer/suitability/11/1002/770.png?species=edulis")
    assert r_suit.status_code == 200
    img_suit = Image.open(io.BytesIO(r_suit.data))
    assert img_suit.size == (256, 256)
    assert img_suit.mode == "RGBA"

    # Cached repeat request must return exact same PNG bytes cleanly
    r_dem_cached = client.get("/tiles/terrain/11/1002/770.png")
    assert r_dem_cached.status_code == 200
    assert r_dem_cached.data == r_dem.data
    r_suit_cached = client.get("/tiles/layer/suitability/11/1002/770.png?species=edulis")
    assert r_suit_cached.status_code == 200
    assert r_suit_cached.data == r_suit.data

    # Audit report API accepts global + per-point month and time_slot
    r_audit = client.post(
        "/api/audit-report?format=json",
        json={
            "species": "edulis",
            "month": 10,
            "time_slot": "manana",
            "points": [
                {"lon": -3.83, "lat": 40.86, "label": "Setal Día"},
                {"lon": -3.82, "lat": 40.85, "label": "Setal Noche", "month": 11, "time_slot": "noche"},
            ],
        },
    )
    assert r_audit.status_code == 200
    audit_json = r_audit.get_json()
    assert audit_json["scenario"] == "climatology"
    assert audit_json["default_month"] == 10
    assert audit_json["default_time_slot"] == "manana"
    assert len(audit_json["points"]) == 2
    assert audit_json["points"][0]["time_slot"] == "manana"
    assert audit_json["points"][1]["month"] == 11
    assert audit_json["points"][1]["time_slot"] == "noche"


def test_closed_beta_private_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("BOLETARIA_PRIVATE_GATE", "1")
    monkeypatch.delenv("BOLETARIA_INVITE_CODES", raising=False)

    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot_gate"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    store = FindingsStore(db_path=tmp_path / "findings_gate.db")
    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=store)
    app = create_app(
        engine=engine,
        findings_store=store,
        account_path=tmp_path / "account_gate.json",
        auth_store=AuthStore(db_path=tmp_path / "auth_gate.db"),
    )
    client = app.test_client()

    # 1. Unauthenticated public pages redirect 302 -> /cuenta
    r_root = client.get("/")
    assert r_root.status_code == 302
    assert r_root.headers.get("Location", "").endswith("/cuenta")

    for gated_path in (
        "/studio",
        "/planes",
        "/ayuda",
        "/qa",
        "/negocio",
        "/recolector",
        "/recolector-plus",
        "/login",
        "/acceso",
        "/static/docs/boletaria_compromiso_sostenibilidad.pdf",
    ):
        r_gated = client.get(gated_path)
        assert r_gated.status_code == 302, f"Expected 302 on {gated_path}, got {r_gated.status_code}"
        loc = r_gated.headers.get("Location", "")
        assert "/cuenta" in loc

    # 2. Allowlisted pages & endpoints remain accessible without auth
    r_cuenta = client.get("/cuenta")
    assert r_cuenta.status_code == 200
    assert b'class="private-gate-locked"' in r_cuenta.data
    assert b"privateGateLoginPanel" in r_cuenta.data

    assert client.get("/api/health").status_code == 200

    r_inv = client.get("/api/auth/invite")
    assert r_inv.status_code == 200
    inv_json = r_inv.get_json()
    assert inv_json["private_gate"] is True
    assert inv_json["google_dev_login"] is True

    monkeypatch.setenv("BOLETARIA_ENV", "production")
    r_inv_prod = client.get("/api/auth/invite")
    assert r_inv_prod.status_code == 200
    assert r_inv_prod.get_json()["google_dev_login"] is False
    monkeypatch.delenv("BOLETARIA_ENV", raising=False)

    # 3. Protected API endpoints (including legacy /api/account/login & register) return 401 when unauthenticated
    for api_path in ("/api/zones", "/api/forecast?species=edulis&scenario=climatology", "/api/inspect?lon=-3.83&lat=40.86"):
        r_api = client.get(api_path)
        assert r_api.status_code == 401, f"Expected 401 on {api_path}, got {r_api.status_code}"
        assert r_api.get_json() == {"error": "authentication_required"}

    r_legacy_login = client.post("/api/account/login", json={"email": "hacker@example.com"})
    assert r_legacy_login.status_code == 401
    assert r_legacy_login.get_json() == {"error": "authentication_required"}

    r_legacy_reg = client.post("/api/account/register", json={"email": "hacker@example.com", "name": "H"})
    assert r_legacy_reg.status_code == 401
    assert r_legacy_reg.get_json() == {"error": "authentication_required"}

    # 4. Authenticated user (session cookie from /api/auth/register -> allowlisted owner) gets full access
    r_reg = client.post(
        "/api/auth/register",
        json={"adult": True, "email": "acorrochanon@gmail.com", "password": "password123", "name": "Owner Boletaria"},
    )
    assert r_reg.status_code == 201

    for ok_path in ("/", "/studio", "/ayuda", "/qa", "/planes", "/cuenta"):
        r_ok = client.get(ok_path)
        assert r_ok.status_code == 200, f"Expected 200 on {ok_path} after auth, got {r_ok.status_code}"
        if ok_path == "/cuenta":
            assert b'class="private-gate-locked"' not in r_ok.data

    assert client.get("/api/zones").status_code == 200
    assert client.get("/api/forecast?species=edulis&scenario=climatology").status_code == 200


def test_ayuda_evolucion_legacy_redirects_301_and_watches_validate_zone_species(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 200.0
    pilot_dir = tmp_path / "pilot_w"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    app = create_app(
        engine=engine,
        account_path=tmp_path / "account_w.json",
        auth_store=AuthStore(db_path=tmp_path / "auth_w.db"),
    )
    client = app.test_client()

    # /ayuda/evolucion redirects 301 -> /ayuda/evolucion-10-dias
    r_red = client.get("/ayuda/evolucion")
    assert r_red.status_code == 301
    assert r_red.headers.get("Location", "").endswith("/ayuda/evolucion-10-dias")
    assert client.get("/ayuda/evolucion-10-dias").status_code == 200

    # /recolector-plus product showcase serves clean HTML with cotos coverage, safety notices and no vendor leaks
    r_rp = client.get("/recolector-plus")
    assert r_rp.status_code == 200
    rp_html = r_rp.data.decode("utf-8")
    for expected in (
        "Recolector+",
        "144",
        "76 municipios",
        "6.700+",
        "Ejemplo ilustrativo",
        "Rascafría",
        ".rp-vision-box strong { color: #FAF9F5; }",
        "micólogo",
        "Amanitas",
        "is-reel",
        'id="rpStage"',
    ):
        assert expected in rp_html, f"Missing {expected!r} in /recolector-plus"
    for absent in ("rpPlayBtn", "rpReplayBtn", "Llama ya al 112", "Navacerrada", "¡Buena pinta!", "Gratis incluye 5 consultas"):
        assert absent not in rp_html, f"Unexpected {absent!r} in /recolector-plus"
    for forbidden in ("AEMET", "ERA5", "Open-Meteo", "Gemini", "Supabase", "GBIF", "iNaturalist", "Micocyl", "Cesefor", "Pro+", "39,00"):
        assert forbidden.lower() not in rp_html.lower(), f"Forbidden term {forbidden!r} leaked in /recolector-plus"

    # Watch validation: reject unknown species or zone_id; accept known zones and cz-/custom_
    r_bad_sp = client.post(
        "/api/notifications/watches",
        json={"date": "2026-10-20", "zone_id": "guadarrama_lozoya", "species": "amanita_falsa"},
    )
    assert r_bad_sp.status_code == 400
    r_bad_z = client.post(
        "/api/notifications/watches",
        json={"date": "2026-10-20", "zone_id": "zona_inexistente", "species": "edulis"},
    )
    assert r_bad_z.status_code == 400

    r_ok = client.post(
        "/api/notifications/watches",
        json={"date": "2026-10-20", "zone_id": "guadarrama_lozoya", "species": "niscalo"},
    )
    assert r_ok.status_code == 201
    r_ok_cz = client.post(
        "/api/notifications/watches",
        json={"date": "2026-10-21", "zone_id": "cz-deadbeef", "species": "cardo"},
    )
    assert r_ok_cz.status_code == 201


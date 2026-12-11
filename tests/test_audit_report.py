from boletus_madrid.api.server import create_app
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine, MultiZoneEngine
from boletus_madrid.reports.audit_pdf import (
    MONTH_LABELS_ES,
    TIME_SLOT_CONFIG,
    evaluate_audit_points,
    generate_audit_report_pdf,
)


def test_audit_report_api_and_pdf(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg)
    app = create_app(engine=engine, account_path=tmp_path / "account.json")
    client = app.test_client()

    # Empty or too many points must fail cleanly
    assert client.post("/api/audit-report", json={"points": []}).status_code == 400
    too_many = [{"lon": -3.83, "lat": 40.86} for _ in range(26)]
    assert client.post("/api/audit-report", json={"points": too_many}).status_code == 400

    # Mixed request: 3 points inside pilot (custom month/time_slot + night slot) + 1 outside (Madrid Centro)
    payload = {
        "species": "edulis",
        "month": 10,
        "time_slot": "mediodia",
        "hour": 13.5,
        "points": [
            {"lon": -3.85723, "lat": 40.83438, "label": "Pinar Morcuera", "month": 10, "time_slot": "manana"},
            {"lon": -3.80500, "lat": 40.89200, "label": "Ladera Canencia", "month": 1, "time_slot": "noche"},
            {"lon": -3.89000, "lat": 40.84000, "label": "Valle Alto"},
            {"lon": -3.70380, "lat": 40.41680, "label": "Madrid Centro"},
        ],
    }

    r_json = client.post("/api/audit-report?format=json", json=payload)
    assert r_json.status_code == 200
    data = r_json.get_json()
    assert data["scenario"] == "climatology"
    assert data["climatology_mode"] == "aemet_historical_monthly"
    assert data["default_month"] == 10
    assert data["default_time_slot"] == "mediodia"
    assert data["summary"]["n_total"] == 4
    assert data["summary"]["n_in_bounds"] == 3
    assert data["summary"]["n_out_of_bounds"] == 1
    assert data["points"][0]["month"] == 10
    assert data["points"][0]["time_slot"] == "manana"
    assert data["points"][0]["hour_solar"] == 9.5
    assert data["points"][1]["month"] == 1
    assert data["points"][1]["time_slot"] == "noche"
    assert data["points"][1]["is_night"] is True
    assert data["points"][1]["terrain"]["instant_sun_illum"] == 0.0
    assert data["points"][2]["month"] == 10
    assert data["points"][2]["time_slot"] == "mediodia"
    # January vs October inferred climatology must yield lower soil temperature in winter
    assert data["points"][1]["microclimate"]["soil_temp_c"] < data["points"][0]["microclimate"]["soil_temp_c"]
    assert data["points"][0]["autumn_150m_pct"] >= data["points"][0]["autumn_exact_pct"]
    assert "terrain" in data["points"][0] and "ecology" in data["points"][0] and "access" in data["points"][0]

    r_pdf = client.post("/api/audit-report", json=payload)
    assert r_pdf.status_code == 200
    assert r_pdf.mimetype == "application/pdf"
    assert r_pdf.data[:4] == b"%PDF"
    assert len(r_pdf.data) > 25_000


def test_multizone_real_audit_pdf_visual_qa(tmp_path):
    assert MONTH_LABELS_ES[10] == "Octubre"
    assert TIME_SLOT_CONFIG["manana"]["hour_solar"] == 9.5
    assert TIME_SLOT_CONFIG["mediodia"]["hour_solar"] == 13.5
    assert TIME_SLOT_CONFIG["tarde"]["hour_solar"] == 17.5
    assert TIME_SLOT_CONFIG["noche"]["hour_solar"] == 21.5

    eng = MultiZoneEngine()
    sample_points = [
        {"lon": -3.85723, "lat": 40.83438, "label": "Pinar Morcuera", "month": 10, "time_slot": "manana"},
        {"lon": -3.48500, "lat": 41.06200, "label": "Sierra del Rincón", "month": 11, "time_slot": "tarde"},
        {"lon": -4.02800, "lat": 40.78500, "label": "Alto Guadarrama", "month": 9, "time_slot": "noche"},
        {"lon": -3.70380, "lat": 40.41680, "label": "Madrid Centro"},
    ]
    audit = evaluate_audit_points(
        eng=eng,
        points=sample_points,
        species="edulis",
        default_month=10,
        default_time_slot="mediodia",
    )
    assert audit["scenario"] == "climatology"
    assert len(audit["zones_meta"]) == 3
    prev_dir = tmp_path / "qa"
    pdf_bytes = generate_audit_report_pdf(audit, preview_dir=prev_dir)
    assert pdf_bytes[:4] == b"%PDF"
    # Page 1 (Summary), Page 2 (3-zone grid crops), Pages 3-4 (4 point cards), Page 5 (2-col metric legend)
    for p_num in range(1, 6):
        assert (prev_dir / f"page_{p_num}.png").exists()

    # Check same location in January vs October produces distinct AEMET climatologies
    jan_oct = evaluate_audit_points(
        eng=eng,
        points=[
            {"lon": -3.85723, "lat": 40.83438, "label": "Enero", "month": 1, "time_slot": "mediodia"},
            {"lon": -3.85723, "lat": 40.83438, "label": "Octubre", "month": 10, "time_slot": "mediodia"},
        ],
        species="edulis",
    )
    p_jan, p_oct = jan_oct["points"]
    assert p_jan["microclimate"]["soil_temp_c"] < p_oct["microclimate"]["soil_temp_c"]
    assert p_jan["microclimate"]["api_mm"] != p_oct["microclimate"]["api_mm"]

    # Single-zone odd-point audit: Page 1 + Page 2 (1 wide crop) + Page 3 (1 card + compact legend)
    odd_audit = evaluate_audit_points(
        eng=eng,
        points=[sample_points[0]],
        species="edulis",
        default_month=10,
        default_time_slot="noche",
    )
    prev_odd = tmp_path / "qa_odd"
    pdf_odd = generate_audit_report_pdf(odd_audit, preview_dir=prev_odd)
    assert pdf_odd[:4] == b"%PDF"
    for p_num in range(1, 4):
        assert (prev_odd / f"page_{p_num}.png").exists()

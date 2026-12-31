import json
from pathlib import Path

from boletus_madrid.account import AccountStore
from boletus_madrid.api.server import create_app
from boletus_madrid.config import DATA_DIR, load_pilot_config
from boletus_madrid.dev import DevPlatformStore, build_rainfall_history
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore


DEV_ADMIN_KEY = "test-dev-admin-key-boletaria"


def _make_dev_test_client(tmp_path: Path, monkeypatch, *, authorized: bool = True):
    monkeypatch.setenv("BOLETARIA_ADMIN_KEY", DEV_ADMIN_KEY)
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    findings_store = FindingsStore(db_path=tmp_path / "findings.db")
    engine = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=findings_store)
    account_store = AccountStore(account_path=tmp_path / "user_account.json")
    dev_store = DevPlatformStore(data_dir=tmp_path)

    # Seed minimal rainfall cache & validation dir in tmp_path so tests are isolated
    aemet_dir = tmp_path / "weather_cache" / "aemet_historical"
    aemet_dir.mkdir(parents=True, exist_ok=True)
    sample_hist = {
        "2024-10-10": {"temp_2m_c": 11.2, "precip_mm": 18.4, "wind_kmh": 9.0},
        "2024-10-11": {"temp_2m_c": 10.5, "precip_mm": 6.2, "wind_kmh": 7.5},
        "2025-10-15": {"temp_2m_c": 12.1, "precip_mm": 12.0, "wind_kmh": 8.0},
    }
    (aemet_dir / "aemet_hist_3104Y_2010_2026.json").write_text(json.dumps(sample_hist), encoding="utf-8")

    app = create_app(
        engine=engine,
        findings_store=findings_store,
        account_store=account_store,
        dev_store=dev_store,
    )
    client = app.test_client()
    if authorized:
        client.environ_base["HTTP_X_BOLETARIA_ADMIN_KEY"] = DEV_ADMIN_KEY
    return client, account_store, findings_store, dev_store


def test_dev_console_blocks_unauthenticated_requests(tmp_path, monkeypatch):
    client, _, _, _ = _make_dev_test_client(tmp_path, monkeypatch, authorized=False)

    assert client.get("/dev").status_code == 403
    assert client.get("/static/dev.js").status_code == 403
    r_ov = client.get("/api/dev/overview")
    assert r_ov.status_code == 403
    assert "error" in r_ov.get_json()


def test_dev_console_ui_and_overview(tmp_path, monkeypatch):
    client, _, _, _ = _make_dev_test_client(tmp_path, monkeypatch)

    r_html = client.get("/dev")
    assert r_html.status_code == 200
    body = r_html.data
    assert b"INTERNAL" in body
    assert b"DEV BRANCH" in body
    assert b"Boletaria" in body
    assert b"Boletar<em" in body
    assert b"Boletiaria" not in body
    assert b"dev.js?v=2" in body
    assert b"Bluelab Pulse Meter" in body
    assert b"Hanna HALO2" in body
    for tab in (b"checkpoints", b"users", b"audit", b"active-learning", b"rainfall", b"deepmind"):
        assert tab in body

    r_js = client.get("/static/dev.js")
    assert r_js.status_code == 200
    assert b"cartocdn" not in r_js.data
    assert b"ign.es/wmts/pnoa-ma" in r_js.data

    r_ov = client.get("/api/dev/overview")
    assert r_ov.status_code == 200
    ov = r_ov.get_json()
    assert len(ov["checkpoints"]) >= 4
    assert any("0.4" in str(cp.get("name", "")) or "0.4" in str(cp.get("id", "")) for cp in ov["checkpoints"])
    assert "datasets" in ov and isinstance(ov["datasets"], list)
    assert "metrics_summary" in ov


def test_dev_users_internal_pins_and_confidence_audit(tmp_path, monkeypatch):
    client, _, findings_store, _ = _make_dev_test_client(tmp_path, monkeypatch)
    r_reg = client.post("/api/account/register", json={"name": "Tester Dev", "email": "dev@boletaria.es"})
    assert r_reg.status_code == 201

    # Seed one valid pin & one obviously out-of-bounds pin
    in_pin = findings_store.add_finding("edulis", -3.83, 40.86, "2026-10-18", found=True, kg=1.2)
    oob_pin = findings_store.add_finding("edulis", -2.20, 42.10, "2026-10-18", found=True, kg=4.5)

    # 1. Users & internal curated pins CRUD
    r_add = client.post(
        "/api/dev/internal-pins",
        json={
            "zone": "guadarrama_lozoya",
            "species": "edulis",
            "lon": -3.831,
            "lat": 40.862,
            "date": "2026-10-18",
            "verified_by": "Equipo Campo",
            "confidence_tag": "verificada_campo",
            "soil_moisture_obs": 0.28,
            "soil_temp_obs": 11.4,
            "soil_ph_obs": 5.4,
            "notes": "Muestra validada con sonda BLE",
        },
    )
    assert r_add.status_code == 201
    pin_id = r_add.get_json()["pin"]["id"]

    r_up = client.get("/api/dev/users-pins")
    assert r_up.status_code == 200
    up = r_up.get_json()
    assert up["kpis"]["user_pins_total"] == 2
    assert up["kpis"]["internal_pins_total"] == 1
    assert any(p["id"] == pin_id for p in up["internal_pins"])

    # 2. Confidence audit scores OOB pin as out_of_confidence and persists quarantine decision
    r_audit = client.get("/api/dev/pin-audit")
    assert r_audit.status_code == 200
    audit = r_audit.get_json()
    assert audit["summary"]["total"] == 2
    audit_oob = next(it for it in audit["items"] if it["finding_id"] == oob_pin["id"])
    assert audit_oob["in_bounds"] is False
    assert audit_oob["out_of_confidence"] is True
    assert audit_oob["corruption_prob_pct"] >= 50.0

    r_dec = client.post(
        f"/api/dev/pin-audit/{oob_pin['id']}/decision",
        json={"decision": "quarantined", "reviewer": "team-qa", "note": "Fuera de polígono"},
    )
    assert r_dec.status_code == 200
    assert r_dec.get_json()["decision"]["decision"] == "quarantined"
    assert r_dec.get_json()["summary"]["quarantined"] == 1

    r_dec_in = client.post(
        f"/api/dev/pin-audit/{in_pin['id']}/decision",
        json={"decision": "approved", "reviewer": "team-qa"},
    )
    assert r_dec_in.status_code == 200
    assert r_dec_in.get_json()["summary"]["approved"] == 1

    r_del = client.delete(f"/api/dev/internal-pins/{pin_id}")
    assert r_del.status_code == 200
    assert r_del.get_json()["deleted"] is True


def test_dev_active_learning_rainfall_and_deepmind_archive(tmp_path, monkeypatch):
    client, _, _, _ = _make_dev_test_client(tmp_path, monkeypatch)

    # 1. Active learning priority regions
    r_al = client.get("/api/dev/active-learning?species=edulis&date=2026-10-18")
    assert r_al.status_code == 200
    al = r_al.get_json()
    assert len(al["targets"]) >= 1
    top = al["targets"][0]
    assert 0.0 <= top["acquisition_score"] <= 100.0
    assert al["geojson"]["type"] == "FeatureCollection"
    assert len(al["geojson"]["features"]) == len(al["targets"])

    # 2. Regional rainfall history + CSV export
    r_rain = client.get("/api/dev/rainfall-history?zone=guadarrama_lozoya&year=2024")
    assert r_rain.status_code == 200
    rain = r_rain.get_json()
    assert rain["selected_year"] == 2024
    assert any(a["year"] == 2024 and abs(a["total_mm"] - 24.6) < 0.05 for a in rain["annual_series"])

    r_csv = client.get("/api/dev/rainfall-history.csv?zone=guadarrama_lozoya&year=2024")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.content_type
    assert b"2024-10-10" in r_csv.data

    # Verify real AEMET multi-station data directory parses cleanly when available
    real_aemet = DATA_DIR / "weather_cache" / "aemet_historical"
    if real_aemet.exists():
        real_rain = build_rainfall_history(DATA_DIR, zone_id="all")
        assert len(real_rain["stations"]) == 10
        assert len(real_rain["annual_series"]) >= 10

    # 3. DeepMind WeatherNext snapshots (capture + manual + delete)
    r_cap = client.post(
        "/api/dev/deepmind-forecasts/snapshot",
        json={
            "mode": "capture",
            "zone": "guadarrama_lozoya",
            "species": "edulis",
            "model_name": "WeatherNext 3",
            "date": "2026-10-18",
            "days": 5,
            "live": False,
            "notes": "Snapshot de prueba captura",
        },
    )
    assert r_cap.status_code == 201
    snap_id = r_cap.get_json()["snapshot"]["id"]
    assert len(r_cap.get_json()["snapshot"]["days"]) == 6

    r_man = client.post(
        "/api/dev/deepmind-forecasts/snapshot",
        json={
            "mode": "manual",
            "zone_id": "guadarrama_lozoya",
            "species": "edulis",
            "model_name": "GenCast",
            "init_date": "2024-10-09",
            "days": [{"date": "2024-10-10", "precip_mm": 15.0, "temp_2m_c": 11.0, "spread_mm": 2.1}],
            "notes": "Comparativa contra AEMET 2024-10-10",
        },
    )
    assert r_man.status_code == 201

    r_list = client.get("/api/dev/deepmind-forecasts")
    assert r_list.status_code == 200
    dm_list = r_list.get_json()
    assert dm_list["count"] == 2
    man_snap = next(s for s in dm_list["snapshots"] if s["model_name"] == "GenCast")
    assert man_snap["days"][0]["obs_precip_mm"] == 18.4

    r_del = client.delete(f"/api/dev/deepmind-forecasts/{snap_id}")
    assert r_del.status_code == 200
    assert client.get("/api/dev/deepmind-forecasts").get_json()["count"] == 1

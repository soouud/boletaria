from boletus_madrid.api.server import create_app
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore


def test_findings_store_crud_and_bayesian_boost(tmp_path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)

    store = FindingsStore(db_path=tmp_path / "findings.db")
    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=store)
    app = create_app(engine=eng, findings_store=store)
    client = app.test_client()

    # Baseline inspection on dry_windy (moderate/low score so boost is clearly measurable)
    lon, lat = -3.84, 40.89
    r_before = client.get(f"/api/inspect?lon={lon}&lat={lat}&species=edulis&date=2026-10-18&scenario=dry_windy")
    assert r_before.status_code == 200
    before_json = r_before.get_json()
    assert before_json["in_bounds"] is True
    score_before = before_json["scores"]["final_suitability_pct"]
    assert before_json["scores"]["findings_boost_pct"] == 0.0

    # Record a confirmed GPS finding at that spot on 2026-10-16 (2 days earlier)
    r_post = client.post(
        "/api/findings",
        json={
            "species": "edulis",
            "lon": lon,
            "lat": lat,
            "date": "2026-10-16",
            "found": True,
            "notes": "Dos ejemplares sanos bajo pino",
        },
    )
    assert r_post.status_code == 201
    created = r_post.get_json()
    fid = created["id"]

    # List findings & verify GeoJSON
    r_list = client.get("/api/findings?species=edulis")
    assert r_list.status_code == 200
    list_json = r_list.get_json()
    assert len(list_json["items"]) == 1
    assert list_json["geojson"]["type"] == "FeatureCollection"
    assert len(list_json["geojson"]["features"]) == 1

    # Inspect again: Bayesian update must strictly increase suitability at the spot
    r_after = client.get(f"/api/inspect?lon={lon}&lat={lat}&species=edulis&date=2026-10-18&scenario=dry_windy")
    after_json = r_after.get_json()
    assert after_json["scores"]["final_suitability_pct"] > score_before
    assert after_json["scores"]["findings_boost_pct"] > 0.0

    # Delete finding and verify score reverts cleanly
    r_del = client.delete(f"/api/findings/{fid}")
    assert r_del.status_code == 200
    r_reverted = client.get(f"/api/inspect?lon={lon}&lat={lat}&species=edulis&date=2026-10-18&scenario=dry_windy")
    assert r_reverted.get_json()["scores"]["final_suitability_pct"] == score_before

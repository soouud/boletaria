import numpy as np

from boletus_madrid.config import load_zones_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_grid, build_zone_static_layers
from boletus_madrid.geo.vector_ingest import map_mfe25_properties_to_host, rasterize_geojson_polygons
from boletus_madrid.model.calibration import compute_roc_auc, evaluate_occurrences
from boletus_madrid.model.engine import MultiZoneEngine


def test_mfe25_code_mapping_and_polygon_rasterization():
    assert map_mfe25_properties_to_host({"Sp1": 21}) == 1   # Pinus sylvestris
    assert map_mfe25_properties_to_host({"SP1": "43"}) == 2  # Quercus pyrenaica
    assert map_mfe25_properties_to_host({"Sp1": 71}) == 4   # Fagus sylvatica
    assert map_mfe25_properties_to_host({"NomSp1": "Castañar de Castanea sativa"}) == 3
    assert map_mfe25_properties_to_host({"formacion": "Jaral de Cistus ladanifer"}) == 6

    zones = load_zones_config()
    zcfg = zones["sierra_oeste"]
    zcfg.resolution_m = 200.0
    grid = build_pilot_grid(zcfg)

    gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"Sp1": 72},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-4.45, 40.28],
                        [-4.35, 40.28],
                        [-4.35, 40.33],
                        [-4.45, 40.33],
                        [-4.45, 40.28],
                    ]],
                },
            }
        ],
    }
    arr = rasterize_geojson_polygons(gj, grid, value_fn=lambda p: float(map_mfe25_properties_to_host(p)))
    assert np.any(arr == 3.0)
    assert np.any(arr == 0.0)


def test_roc_auc_exact():
    assert compute_roc_auc(np.array([0.8, 0.9]), np.array([0.1, 0.2])) == 1.0
    assert compute_roc_auc(np.array([0.1, 0.2]), np.array([0.8, 0.9])) == 0.0
    assert abs(compute_roc_auc(np.array([0.5, 0.5]), np.array([0.5, 0.5])) - 0.5) < 1e-6


def test_multizone_engine_and_calibration(tmp_path):
    zones = load_zones_config()
    subset = {"guadarrama_lozoya": zones["guadarrama_lozoya"], "sierra_oeste": zones["sierra_oeste"]}
    for zid, zcfg in subset.items():
        zcfg.resolution_m = 200.0
        grid, layers = build_zone_static_layers(zcfg)
        save_raster_stack(tmp_path / zid, grid, layers)

    eng = MultiZoneEngine(zones_root=tmp_path, zones_cfg=subset)
    assert set(eng.engines.keys()) == {"guadarrama_lozoya", "sierra_oeste"}

    # Inspect point in Sierra Oeste (warm B. aereus zone)
    insp_so = eng.inspect_point(-4.42, 40.30, species="aereus", scenario="early_warm_storm")
    assert insp_so["in_bounds"] is True
    assert insp_so["zone_id"] == "sierra_oeste"

    # Inspect point in Madrid Centro (outside both zones)
    insp_out = eng.inspect_point(-3.7038, 40.4168, species="edulis")
    assert insp_out["in_bounds"] is False
    assert insp_out["distance_km"] > 30.0

    # Calibration report using top sectors from Sierra Oeste as synthetic presences
    summ = eng.get_summary(species="aereus", scenario="early_warm_storm", zone_id="sierra_oeste")
    presences = [{"lon": s["lon"], "lat": s["lat"], "eventDate": "2026-09-20"} for s in summ["top_sectors"][:4]]
    report = evaluate_occurrences(eng, presences, species="aereus", scenario="early_warm_storm")
    assert report["evaluated_presences"] == len(presences)
    assert report["roc_auc"] is not None and report["roc_auc"] > 0.70

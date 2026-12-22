"""Trees and soil come from official maps, not from the altitude formula that filled the gaps before."""

import json

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.vector_ingest import map_idecyl_lithology
from boletus_madrid.model.engine import MultiZoneEngine

DAY = "2026-10-20"


@pytest.fixture(scope="module")
def engines():
    return MultiZoneEngine().engines


@pytest.mark.parametrize("zone, lon, lat", [
    ("avila_gredos", -4.545, 40.425),  # El Burguillo reservoir
    ("avila_gredos", -4.7075, 40.4118),  # Navaluenga
    ("avila_gredos", -4.787, 40.412),  # Burgohondo
    ("soria_urbion", -2.882, 41.936),  # Covaleda
    ("soria_pinar_grande", -2.785, 41.809),  # Abejar
    ("segovia_montes", -4.006, 40.901),  # La Granja
])
def test_no_forest_on_towns_and_reservoirs(engines, zone, lon, lat):
    out = engines[zone].inspect_point(lon, lat, species="edulis", target_date=DAY)
    assert out["ecology"]["host_id"] == 0
    assert out["scores"]["final_suitability_pct"] == 0


@pytest.mark.parametrize("zone, lon, lat, text", [
    ("segovia_montes", -4.03, 40.86, "Pinus sylvestris"),  # Valsaín
    ("avila_gredos", -4.57083, 40.32527, "Castanea sativa"),  # Casillas
])
def test_known_forests_keep_their_tree(engines, zone, lon, lat, text):
    static = engines[zone]
    out = static.inspect_point(lon, lat, species="edulis", target_date=DAY)
    assert text in out["ecology"]["host_label"] or "fire" in out


def test_every_zone_uses_official_trees():
    report = json.loads((DATA_DIR / "validation" / "forest_layers.json").read_text(encoding="utf-8"))["comarcas"]
    for zone in load_zones_config():
        assert (DATA_DIR / "zones" / zone / "forest.npz").exists()
        # Where Madrid already had a real map, both official sources must tell the same story
        assert report[zone].get("examen_madrid_coincide_pct", 100) > 97


def test_madrid_interior_is_untouched():
    path = DATA_DIR / "zones" / "guadarrama_lozoya"
    new, old = load_raster_stack(path, fires=False)[1], load_raster_stack(path, fires=False, forest=False)[1]
    same = new["forest_official"] == 0
    assert same.mean() > 0.95
    for key in ("host_id", "fcc_pct", "soil_ph"):
        np.testing.assert_allclose(new[key][same], old[key][same], atol=0.51 if key == "fcc_pct" else 1e-6)


@pytest.mark.parametrize("text, acid", [
    ("Dolomías, dolomías tableadas y calizas", False),
    ("Calizas arenosas, areniscas y margas", False),
    ("Ortoneises glandulares (a veces +/- migmatizados)", True),
    ("Facies común Biotíticos de grano grueso-medio +/- porfídicos", True),
    ("Conglomerados, arenas y niveles margosos", True),
    ("Pizarras, microconglomerados, areniscas y calizas dolomías intercaladas", True),
])
def test_first_rock_decides_the_soil(text, acid):
    assert (map_idecyl_lithology(text)[0] < 6.0) is acid

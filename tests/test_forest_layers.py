"""Trees and soil come from official maps, not from the altitude formula that filled the gaps before."""

import json

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_regional_zones, load_zones_config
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
    for zone in load_regional_zones():
        # Where Madrid already had a real map, both official sources must tell the same story
        assert report[zone].get("examen_madrid_coincide_pct", 100) > 97


def test_madrid_interior_is_untouched():
    path = DATA_DIR / "zones" / "guadarrama_lozoya"
    new, old = load_raster_stack(path, fires=False)[1], load_raster_stack(path, fires=False, forest=False)[1]
    same = new["forest_official"] == 0
    assert same.mean() > 0.95
    for key in ("host_id", "fcc_pct", "soil_ph"):
        np.testing.assert_allclose(new[key][same], old[key][same], atol=0.51 if key == "fcc_pct" else 1e-6)


@pytest.mark.parametrize("text, pure_karst", [
    ("Dolomías, dolomías tableadas y calizas", True),
    ("Calizas y margas", True),
    ("Calizas arenosas, areniscas y margas", False),
    ("Ortoneises glandulares (a veces +/- migmatizados)", False),
    ("Facies común Biotíticos de grano grueso-medio +/- porfídicos", False),
    ("Conglomerados, arenas y niveles margosos", False),
    ("Pizarras, microconglomerados, areniscas y calizas dolomías intercaladas", False),
])
def test_first_rock_decides_the_soil(text, pure_karst):
    ph, _ = map_idecyl_lithology(text)
    assert (ph >= 7.0) is pure_karst
    if not pure_karst:
        assert ph < 6.5


def test_laguna_negra_and_urbion_forest_have_habitable_ph(engines):
    """High Sierra de Urbión Purbeck/Weald forests must not be hard-zeroed as pure karst (pH 7.65)."""
    urb = engines["soria_urbion"]
    for lon, lat in ((-2.848, 42.000), (-2.930, 42.000)):
        out = urb.inspect_point(lon, lat, species="edulis", target_date=DAY)
        assert out["ecology"]["soil_ph"] < 6.5


def test_sierra_oeste_madrid_pines_keep_real_species(engines):
    """Madrid interior pines in Sierra Oeste must retain real species codes (e.g. P. pinea/pinaster)."""
    st = engines["sierra_oeste"].static
    mad_pines = (st["forest_official"] == 0) & (np.rint(st["host_id"]) == 1)
    assert mad_pines.any()
    codes = set(np.unique(np.rint(st["tree_species"][mad_pines]).astype(int)).tolist())
    assert 23 in codes or 26 in codes

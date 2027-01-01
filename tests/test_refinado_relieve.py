"""El relieve no lleva picos falsos, el bosque de la orilla no es agua y en el borde sin datos la ficha lo dice."""

from pathlib import Path

import numpy as np
import pytest

from boletus_madrid.config import load_zones_config
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.terrain import cliff_cells, compute_slope_aspect, repair_dem
from boletus_madrid.geo.vector_ingest import soil_under_trees
from boletus_madrid.model.engine import MultiZoneEngine

ZONES = Path(__file__).resolve().parents[1] / "data/zones"
# Riscos de verdad, vistos uno a uno: (fila, columna)
CLIFFS = {
    "alto_guadarrama": [(117, 232)],
    "soria_urbion": [(6, 238)],
    "burgos_pinares": [(51, 211)],
    "rioja_cameros": sorted([
        (0, 130), (0, 285), (0, 286), (0, 287), (3, 281), (4, 280), (6, 124), (10, 114), (13, 139), (14, 141),
        (17, 146), (22, 90), (26, 81), (49, 224), (50, 224), (51, 66), (55, 77), (58, 90), (90, 17), (94, 26),
        (94, 38), (95, 38), (97, 39), (101, 36), (103, 38), (103, 75), (105, 38), (107, 1), (109, 8), (111, 7),
        (112, 7), (114, 78), (115, 74), (117, 20), (118, 20), (142, 109), (146, 103), (147, 103), (196, 0),
        (202, 0), (300, 138), (319, 0), (320, 8), (344, 0), (393, 42),
    ]),
}


@pytest.fixture(scope="module")
def engine():
    return MultiZoneEngine()


@pytest.mark.parametrize("zone", sorted(load_zones_config()))
def test_no_comarca_has_spikes_in_its_relief(zone):
    _, st = load_raster_stack(ZONES / zone)
    assert [tuple(map(int, rc)) for rc in np.argwhere(cliff_cells(st["dem"]))] == CLIFFS.get(zone, [])


@pytest.mark.parametrize("zone", ["cantalojas_galve", "burgos_pinares"])
def test_what_comes_from_the_relief_was_redone_with_it(zone):
    grid, st = load_raster_stack(ZONES / zone)
    again = compute_slope_aspect(st["dem"], grid.resolution_m)
    for k in ("slope_deg", "northness"):
        np.testing.assert_allclose(st[k], again[k], atol=1e-3, err_msg=k)


def test_the_broken_corner_of_cantalojas_is_ground_again(engine):
    out = engine.inspect_point(-3.2668, 41.1953, zone_id="cantalojas_galve", scenario="climatology", target_date="2027-10-20")
    assert 1480 < out["terrain"]["elevation_m"] < 1515  # decía 1.831 m
    assert out["terrain"]["slope_deg"] < 25


def _ground():
    r, c = np.mgrid[0:300, 0:300] * 5.0
    fine = 1000.0 + 0.4 * c + 60.0 * np.sin(r / 180.0)
    fine[:, 200:] += 45.0  # un cortado de verdad, a lo largo de todo el mapa
    return np.rint(fine), np.rint(fine.reshape(30, 10, 30, 10)[:, 4:6, :, 4:6].mean(axis=(1, 3))).astype(np.float32)


def test_spikes_go_and_real_cliffs_stay():
    fine, dem = _ground()
    good, untouched = repair_dem(dem, fine)
    assert not untouched.any() and np.array_equal(good, dem)
    noisy, broken = fine.copy(), dem.copy()
    for r, c in ((5, 6), (6, 8), (7, 7), (20, 12)):
        noisy[r * 10 + 4 : r * 10 + 6, c * 10 + 3 : c * 10 + 7] += 220.0
        broken[r, c] += 220.0
    noisy[150:153, 150:153] -= 300.0  # un pozo que la malla no llegó a coger: no hay nada que corregir
    fixed, wrong = repair_dem(broken, noisy)
    assert sorted(map(tuple, np.argwhere(wrong).tolist())) == [(5, 6), (6, 8), (7, 7), (20, 12)]
    assert np.abs(fixed - dem).max() <= 3.0 and np.array_equal(fixed[~wrong], dem[~wrong])


def test_a_wide_hole_in_the_source_never_spoils_a_good_map():
    """Pasa hoy en Pinar Grande: el modelo de 5 m del IGN tiene un hoyo falso de 200 m y nuestra malla no."""
    fine, dem = _ground()
    fine[100:140, 60:100] -= 70.0
    fixed, wrong = repair_dem(dem, fine)
    assert not wrong.any() and np.array_equal(fixed, dem)


def test_the_two_models_must_be_the_same_rectangle():
    with pytest.raises(ValueError):
        repair_dem(np.zeros((10, 10)), np.zeros((95, 100)))


def test_wood_on_the_shore_takes_the_soil_next_to_it():
    host = np.array([[1, 1, 0, 0, 2]])
    ph = np.array([[5.1, 6.8, 6.8, 6.8, np.nan]])
    sand = np.array([[52.0, 0.0, 0.0, 0.0, np.nan]])
    new_ph, new_sand, changed = soil_under_trees(host, ph, sand)
    assert changed.tolist() == [[False, True, False, False, False]]
    np.testing.assert_array_equal(new_ph, [[5.1, 5.1, 6.8, 6.8, np.nan]])
    np.testing.assert_array_equal(new_sand, [[52.0, 52.0, 0.0, 0.0, np.nan]])


@pytest.mark.parametrize("zone", sorted(load_zones_config()))
def test_no_forest_grows_on_water(zone):
    _, st = load_raster_stack(ZONES / zone, fires=False)
    assert not ((st["soil_sand_pct"] == 0) & (st["host_id"] > 0.5)).any()


def test_the_edge_without_data_says_so(engine):
    inside_outline = engine.inspect_point(-4.52, 40.2825, zone_id="avila_gredos")
    assert not inside_outline["in_bounds"] and inside_outline["edge_without_data"]
    assert inside_outline["message"].startswith("Aquí no tenemos datos") and "250 m antes" in inside_outline["message"]
    assert "scores" not in inside_outline and "legal" not in inside_outline
    far = engine.inspect_point(-5.6, 40.2825)
    assert not far["in_bounds"] and not far["edge_without_data"] and "zonas modeladas" in far["message"]

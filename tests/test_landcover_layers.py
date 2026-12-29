"""Tests for official open-habitat (`landcover.npz`) mappers, Pinus radiata host mapping, and fire-mask guards."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import GridSpec, load_raster_stack, save_raster_stack
from boletus_madrid.geo.pilot_data import OPEN_HABITAT_CODES, OPEN_HABITAT_LABELS_ES
from boletus_madrid.geo.vector_ingest import (
    MFE25_CODE_TO_HOST,
    map_clc_siose_to_open_habitat,
    map_idem_mtforest_to_open_habitat,
    map_mfe25_properties_to_host,
    map_mfe_ff_uso_to_open_habitat,
)


def test_pinus_radiata_code_mapped_to_pine_host():
    assert MFE25_CODE_TO_HOST[28] == 1
    assert map_mfe25_properties_to_host({"Sp1": 28}) == 1
    assert map_mfe25_properties_to_host({"c_sp1_id": "28"}) == 1


def test_open_habitat_code_tables_complete():
    assert set(OPEN_HABITAT_CODES.keys()) == {0, 1, 2, 3, 4}
    assert set(OPEN_HABITAT_LABELS_ES.keys()) == {0, 1, 2, 3, 4}
    assert OPEN_HABITAT_CODES[0] == "no_apto"
    assert OPEN_HABITAT_CODES[1] == "pastizal_seco"
    assert OPEN_HABITAT_CODES[2] == "pastizal_matorral_erial"
    assert OPEN_HABITAT_CODES[3] == "dehesa_abierta"
    assert OPEN_HABITAT_CODES[4] == "prado_fresco"


@pytest.mark.parametrize(
    "props,expected",
    [
        # Positive open classes (1..4)
        ({"id_claifn": 142, "nb_tipestr": "Herbazal-Pastizal", "nm_fccarb": 0}, 1),
        ({"id_claifn": 142, "nb_tipestr": "Herbazal-Pastizal", "nb_forher": "Pastizal de alta montaña", "nm_fccarb": 0}, 4),
        ({"id_claifn": 142, "nb_tipestr": "Prados", "nm_fccarb": 0}, 4),
        ({"id_claifn": 141, "nb_tipestr": "Pastizal-Matorral", "nb_format": "Tomillar", "nm_fccarb": 5}, 2),
        ({"id_claifn": 141, "nb_tipestr": "Matorral", "nb_format": "Cantuesal", "nm_fccarb": 0}, 2),
        ({"id_claifn": 111, "nb_tipestr": "Bosque Adehesado", "id_sp1": 45, "nm_fccarb": 22}, 3),
        ({"id_claifn": 121, "nb_tipestr": "Arbolado ralo", "id_sp1": 43, "nm_fccarb": 20}, 3),
        ({"id_claifn": 171, "nb_tipestr": "Herbazal-Pastizal con arbolado disperso", "nm_fccarb": 15}, 3),
        ({"id_claifn": 171, "nb_tipestr": "Herbazal-Pastizal con arbolado disperso", "nm_fccarb": 5}, 2),
        # Hard-zero exclusions
        ({"id_claifn": 300, "nb_tipestr": "Artificial", "nm_fccarb": 0}, 0),
        ({"id_claifn": 500, "nb_tipestr": "Aguas", "nm_fccarb": 0}, 0),
        ({"id_claifn": 200, "nb_tipestr": "Agrícola", "nm_fccarb": 0}, 0),
        ({"id_claifn": 143, "nb_tipestr": "Humedales", "nm_fccarb": 0}, 0),
        ({"id_claifn": 151, "nb_tipestr": "Teselas con escasa o nula vegetación", "nm_fccarb": 0}, 0),
        ({"id_claifn": 111, "nb_tipestr": "Bosque", "id_sp1": 21, "nm_fccarb": 65}, 0),
        ({"id_claifn": 111, "nb_tipestr": "Bosque Adehesado", "id_sp1": 45, "nm_fccarb": 35}, 0),
        ({"id_claifn": 121, "nb_tipestr": "Arbolado ralo", "id_sp1": 21, "nm_fccarb": 25}, 0),
        ({"id_claifn": 141, "nb_tipestr": "Pastizal-Matorral", "nb_format": "Jaral", "nm_fccarb": 5}, 0),
        ({"id_claifn": 141, "nb_tipestr": "Matorral", "nb_format": "Piornal", "nm_fccarb": 0}, 0),
        ({"id_claifn": 141, "nb_tipestr": "Matorral", "nb_format": "Brezal", "nm_fccarb": 0}, 0),
        ({"id_claifn": 142, "nb_tipestr": "Herbazal-Pastizal", "descr_clamfe": "Zona quemada", "nm_fccarb": 0}, 0),
    ],
)
def test_map_mfe_ff_uso_to_open_habitat(props, expected):
    assert map_mfe_ff_uso_to_open_habitat(props) == expected


@pytest.mark.parametrize(
    "props,expected",
    [
        ({"DS_CLAIFN": "Herbazal o pastizal", "DS_USOSSUE": "Desarbolado", "NM_FCC_L24": 0}, 1),
        ({"DS_CLAIFN": "Herbazal o pastizal", "DS_FORHER": "Pastizal de alta montaña", "NM_FCC_L24": 0}, 4),
        ({"DS_CLAIFN": "Dehesa", "DS_SP1": "Quercus ilex", "NM_FCC_L24": 20}, 3),
        ({"DS_CLAIFN": "Matorral", "DS_USOSSUE": "Desarbolado", "DS_FORMAT": "Tomillar", "NM_FCC_L24": 0}, 2),
        # Hard-zero exclusions
        ({"DS_CLAIFN": "Matorral", "DS_USOSSUE": "Desarbolado", "DS_FORMAT": "Jaral", "NM_FCC_L24": 0}, 0),
        ({"DS_CLAIFN": "Dehesa", "DS_SP1": "Quercus ilex", "NM_FCC_L24": 40}, 0),
        ({"DS_CLAIFN": "Urbano", "DS_USOSSUE": "Artificial", "NM_FCC_L24": 0}, 0),
        ({"DS_CLAIFN": "Aguas", "DS_USOSSUE": "Embalse", "NM_FCC_L24": 0}, 0),
    ],
)
def test_map_idem_mtforest_to_open_habitat(props, expected):
    assert map_idem_mtforest_to_open_habitat(props) == expected


@pytest.mark.parametrize(
    "code,expected",
    [
        (321, 1),
        ("3.2.1", 1),
        (322, 2),
        (323, 2),
        (243, 3),
        (244, 3),
        (231, 4),
        (111, 0),
        (212, 0),
        (312, 0),
        (332, 0),
        (512, 0),
        ("Pastizal seco", 1),
        ("Erial mediterráneo", 2),
        ("Dehesa abierta", 3),
        ("Prado fresco", 4),
        ("Tejido urbano continuo", 0),
        ("Cultivo de regadío", 0),
        ("Embalse de agua", 0),
    ],
)
def test_map_clc_siose_to_open_habitat(code, expected):
    assert map_clc_siose_to_open_habitat(code) == expected


def test_load_raster_stack_synthetic_fire_guard_and_optional_absence(tmp_path: Path):
    grid = GridSpec(crs="EPSG:25830", min_x=400000.0, max_y=4500400.0, resolution_m=100.0, width=4, height=4)
    base = {
        "dem": np.full((4, 4), 1100.0, dtype=np.float32),
        "host_id": np.full((4, 4), 1.0, dtype=np.float32),
        "fcc_pct": np.full((4, 4), 60.0, dtype=np.float32),
    }
    save_raster_stack(tmp_path, grid, base)

    # Without landcover.npz: key is omitted cleanly
    _, layers_no_lc = load_raster_stack(tmp_path, fires=True)
    assert "open_habitat_id" not in layers_no_lc
    assert float(layers_no_lc["host_id"][0, 0]) == 1.0

    # Add landcover.npz + fire.npz where top-left cell burned in 2026
    open_arr = np.array(
        [
            [1, 2, 3, 4],
            [0, 1, 2, 0],
            [1, 1, 0, 3],
            [4, 0, 2, 1],
        ],
        dtype=np.uint8,
    )
    fire_year = np.zeros((4, 4), dtype=np.int16)
    fire_dnbr = np.zeros((4, 4), dtype=np.int16)
    fire_year[0, 0] = 2026
    fire_dnbr[0, 0] = 550
    fire_year[0, 1] = 2025
    fire_dnbr[0, 1] = 420
    np.savez_compressed(tmp_path / "landcover.npz", open_habitat_id=open_arr)
    np.savez_compressed(tmp_path / "fire.npz", fire_year=fire_year, fire_dnbr=fire_dnbr)

    # fires=True zeroes open_habitat_id on burned cells, preserves unburned cells
    _, layers_f = load_raster_stack(tmp_path, fires=True)
    assert layers_f["open_habitat_id"].dtype == np.float32
    assert float(layers_f["open_habitat_id"][0, 0]) == 0.0
    assert float(layers_f["open_habitat_id"][0, 1]) == 0.0
    assert float(layers_f["open_habitat_id"][0, 2]) == 3.0
    assert float(layers_f["open_habitat_id"][0, 3]) == 4.0
    # Unburned host_id untouched
    assert float(layers_f["host_id"][0, 2]) == 1.0

    # fires=False restores pre-fire open_habitat_id
    _, layers_nf = load_raster_stack(tmp_path, fires=False)
    assert float(layers_nf["open_habitat_id"][0, 0]) == 1.0
    assert float(layers_nf["open_habitat_id"][0, 1]) == 2.0


def test_pilot_guadarrama_without_landcover_loads_cleanly():
    pilot_dir = DATA_DIR / "pilot_guadarrama"
    if not pilot_dir.exists():
        pytest.skip("pilot_guadarrama not present")
    _, layers = load_raster_stack(pilot_dir, fires=True)
    if not (pilot_dir / "landcover.npz").exists():
        assert layers.get("open_habitat_id") is None


def test_all_eight_zones_landcover_rasters_valid_and_fire_guarded():
    zones = load_zones_config()
    assert len(zones) == 8

    for zid in zones:
        zdir = DATA_DIR / "zones" / zid
        lc_path = zdir / "landcover.npz"
        assert lc_path.exists(), f"Missing {lc_path}"

        grid, st_f = load_raster_stack(zdir, fires=True)
        _, st_nf = load_raster_stack(zdir, fires=False)
        open_f = st_f["open_habitat_id"]
        open_nf = st_nf["open_habitat_id"]

        assert open_f.shape == (grid.height, grid.width)
        assert open_f.dtype == np.float32
        assert np.all(np.isfinite(open_f))
        unique_vals = set(np.unique(open_f).tolist())
        assert unique_vals.issubset({0.0, 1.0, 2.0, 3.0, 4.0}), f"{zid}: unexpected classes {unique_vals}"
        assert (open_f > 0).sum() > 0, f"{zid}: expected non-empty open habitat"

        # Fire guard strictly zeroes open_habitat_id wherever fire_year > 0
        fire_year = st_f.get("fire_year")
        if fire_year is not None and (fire_year > 0).any():
            assert np.all(open_f[fire_year > 0] == 0.0), f"{zid}: burned pixels must have open_habitat_id == 0"

        # Zero regression on host_id (matches forest.npz exactly when fires=False)
        forest_host = np.load(zdir / "forest.npz")["host_id"].astype(np.float32)
        assert np.array_equal(st_nf["host_id"], forest_host), f"{zid}: host_id altered!"


def test_validation_report_and_sanity_zero_points():
    report_path = DATA_DIR / "validation" / "landcover_layers.json"
    assert report_path.exists(), f"Missing {report_path}"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    zones = load_zones_config()
    assert set(report["comarcas"].keys()) == set(zones.keys())
    assert len(report["sanity_checks_cero"]) >= 10
    for chk in report["sanity_checks_cero"]:
        assert chk["ok"] is True, f"Sanity zero failed: {chk}"
        assert chk["open_habitat_id"] == 0

    # Double-check independently via load_raster_stack
    for chk in report["sanity_checks_cero"]:
        grid, st = load_raster_stack(DATA_DIR / "zones" / chk["zone"], fires=True)
        ux, uy = wgs84_to_utm30n(chk["lon"], chk["lat"])
        rf, cf = grid.xy_to_rowcol(ux, uy)
        val = int(round(float(st["open_habitat_id"][int(round(float(rf))), int(round(float(cf)))])))
        assert val == 0, f"Expected 0 at {chk['label']}, got {val}"

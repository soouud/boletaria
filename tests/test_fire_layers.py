"""The forest map predates the 2025-2026 wildfires: burnt forest must not be recommended."""

import json

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model.engine import MultiZoneEngine

DAY = "2026-10-20"


@pytest.fixture(scope="module")
def engines():
    return MultiZoneEngine().engines


@pytest.mark.parametrize("zone", ["avila_gredos", "sierra_oeste"])
@pytest.mark.parametrize("species", ["edulis", "aereus"])
def test_burnt_forest_has_no_potential(engines, zone, species):
    eng = engines[zone]
    burnt = eng.static["fire_year"] > 0
    suit = eng.evaluate(species=species, target_date=DAY)["final_suitability"]
    assert burnt.mean() > 0.2
    assert float(suit[burnt].max()) == 0.0
    assert float(suit[~burnt].max()) > 0.5
    for s in eng.get_summary(species=species, target_date=DAY)["top_sectors"]:
        assert "fire" not in eng.inspect_point(s["lon"], s["lat"], species=species, target_date=DAY)


def test_inspector_explains_the_fire(engines):
    out = engines["avila_gredos"].inspect_point(-4.600, 40.380, species="edulis", target_date=DAY, public_api=True)
    assert out["fire"]["year"] == 2026 and "quemada" in out["ecology"]["host_label"]


def test_past_studies_can_use_the_forest_as_it_was(monkeypatch):
    zone = DATA_DIR / "zones" / "avila_gredos"
    now, before = load_raster_stack(zone)[1], load_raster_stack(zone, fires=False)[1]
    assert "fire_year" not in before
    assert np.count_nonzero(before["host_id"]) > 1.8 * np.count_nonzero(now["host_id"])
    monkeypatch.setenv("BOLETARIA_IGNORE_FIRES", "1")
    np.testing.assert_array_equal(load_raster_stack(zone)[1]["host_id"], before["host_id"])


def test_satellite_and_perimeter_agree():
    """Few false alarms in untouched forest and enough clear images in the two big fires."""
    data = json.loads((DATA_DIR / "validation" / "fire_layers.json").read_text(encoding="utf-8"))["comarcas"]
    for zone in ("avila_gredos", "sierra_oeste"):
        big = max(data[zone]["incendios"], key=lambda f: f["quemado_ha"])
        assert big["falsa_alarma_bosque_control_pct"] < 1 and big["sin_imagen_pct"] < 5
        assert 0.85 < big["quemado_ha"] / big["perimetro_effis_ha"] < 1.15


@pytest.mark.parametrize("zone", ["avila_gredos", "sierra_oeste"])
def test_burned_areas_emitted_in_cotos_geojson(engines, zone):
    """Burned forest scars must be emitted as kind='burned' polygons in /api/cotos for Studio map clarity."""
    fc = engines[zone].get_cotos_geojson()
    burned = [f for f in fc["features"] if f["properties"].get("kind") == "burned"]
    assert len(burned) == 1
    props = burned[0]["properties"]
    assert props["autumn_only"] is False
    assert "Zona quemada" in props["name"]
    assert "incendios" in props.get("permit_info", "").lower()

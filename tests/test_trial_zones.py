"""Comarcas en prueba (config/trial_zones.yaml): no salen en la app salvo que se activen a propósito, y nunca en producción."""

import json
from pathlib import Path

import numpy as np
import pytest

from boletus_madrid import config
from boletus_madrid.geo import legal_official
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model import shadow, when_blend
from boletus_madrid.recolector import context_builder, places

ROOT = Path(__file__).resolve().parents[1]
ZONE = "cantalojas_galve"


def _forget():
    legal_official._REFS = None
    shadow._CACHE.clear()
    places._index.cache_clear()


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv("BOLETARIA_TRIAL_ZONES", raising=False)
    _forget()
    yield
    _forget()


@pytest.fixture
def trial(monkeypatch):
    monkeypatch.delenv("BOLETARIA_ENV", raising=False)
    monkeypatch.setenv("BOLETARIA_TRIAL_ZONES", "1")
    _forget()
    yield
    _forget()


def _map_page():
    from boletus_madrid.api.server import create_app
    from boletus_madrid.model.engine import MultiZoneEngine

    return create_app(MultiZoneEngine()).test_client().get("/mapa").get_data(as_text=True)


def test_hidden_by_default(off):
    assert ZONE not in config.load_zones_config()
    assert config.trial_zones_for_web() == []
    assert not places.find_places("setas en Galve de Sorbe", "guadarrama_lozoya")
    assert "301" not in legal_official.load_legal_refs()
    assert ZONE not in shadow.load_model()["zones"]
    assert "Cantalojas" not in _map_page()


def test_never_in_production(trial, monkeypatch):
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    assert ZONE not in config.load_zones_config()
    assert config.trial_zones_for_web() == []


def test_nothing_about_it_in_the_published_files():
    for path in [*(ROOT / "web").glob("*.html"), *(ROOT / "web").glob("*.js"), ROOT / "config/places.json", ROOT / "config/legal_refs.json"]:
        assert "Cantalojas" not in path.read_text(encoding="utf-8"), path.name


def test_shown_when_enabled(trial):
    assert list(config.load_zones_config())[-1] == ZONE
    assert "Cantalojas" in _map_page()
    assert places.find_places("setas en Galve de Sorbe", ZONE)[0]["z"] == ZONE


def test_layers_fit_together(trial):
    grid, st = load_raster_stack(ROOT / "data/zones" / ZONE)
    shape = (grid.height, grid.width)
    for k in ("host_id", "soil_ph", "legal_zone", "legal_ref", "walk_min", "fire_year", "open_habitat_id"):
        assert st[k].shape == shape, k
    refs = legal_official.load_legal_refs()
    codes = {int(c) for c in np.unique(np.rint(st["legal_ref"]))} - {0}
    assert codes <= {int(k) for k in refs}
    # Los pueblos que venden permiso, y solo ellos, salen como regulados
    owners = {refs[str(c)]["municipality"] for c in codes if 300 < c < 310}
    assert owners == {"Cantalojas", "Galve de Sorbe", "Condemios de Arriba", "Condemios de Abajo", "Campisábalos", "Albendiego"}
    assert set(np.unique(st["legal_zone"][(st["legal_ref"] > 300) & (st["legal_ref"] < 310)])) == {1.0}
    # El incendio de La Mierla (julio de 2026) quita el potencial de más de 3.000 ha
    burnt = st["fire_year"] > 0
    assert burnt.sum() * grid.resolution_m**2 / 1e4 > 3000
    assert not st["host_id"][burnt].any()


def test_the_frozen_model_only_gains_what_is_normal_there(trial, monkeypatch):
    with_trial = shadow.load_model()
    assert with_trial["zones"][-1] == ZONE and when_blend.level_in_past_year(ZONE, "edulis", 2023, 290) is not None
    monkeypatch.delenv("BOLETARIA_TRIAL_ZONES")
    shadow._CACHE.clear()
    frozen = shadow.load_model()
    n = len(frozen["zones"])
    for k, v in frozen.items():
        per_zone = k in ("zones", "zone_elev_m", "past_scores", "stations") or k.startswith("normal_")
        assert np.array_equal(with_trial[k][:n] if per_zone else with_trial[k], v, equal_nan=v.dtype.kind == "f"), k


def test_a_comarca_never_borrows_the_permits_of_another(trial):
    own = {g["name"] for g in context_builder.find_matching_permit_guides("¿Qué permiso necesito aquí?", ZONE)}
    assert "Montes de Cantalojas" in own and not any("Rascafría" in n for n in own)
    assert context_builder.find_matching_permit_guides("¿Qué permiso necesito aquí?", "comarca_sin_guia") == []


def test_blind_sheet_answers_are_balanced():
    d = json.loads((ROOT / "data/validation/cantalojas_hoja_a_ciegas.json").read_text(encoding="utf-8"))["parajes"]
    assert [p["n"] for p in d] == list(range(1, 13))
    assert sum(p["mapa"] == "buena" for p in d) == 6

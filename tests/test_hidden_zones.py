"""Las comarcas ocultas: montadas para examinarlas, pero nadie las ve."""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.model.suitability import compute_static_habitat

NAVARRA = ("navarra_ultzama", "navarra_erro")
HIDDEN = (*NAVARRA, "teruel_albarracin")


@pytest.fixture(autouse=True)
def _sin_permiso(monkeypatch):
    monkeypatch.delenv("BOLETARIA_HIDDEN_ZONES", raising=False)
    monkeypatch.delenv("BOLETARIA_ENV", raising=False)
    monkeypatch.delenv("K_SERVICE", raising=False)


def test_no_salen_en_la_lista_de_comarcas(monkeypatch):
    assert len(load_zones_config()) == 11 and not set(HIDDEN) & set(load_zones_config())
    assert set(HIDDEN) < set(load_zones_config(include_hidden=True))
    monkeypatch.setenv("BOLETARIA_HIDDEN_ZONES", "1")
    assert set(HIDDEN) < set(load_zones_config())
    # En producción no se ven ni pidiéndolo
    monkeypatch.setenv("BOLETARIA_ENV", "production")
    assert not set(HIDDEN) & set(load_zones_config())
    monkeypatch.delenv("BOLETARIA_ENV")
    monkeypatch.setenv("K_SERVICE", "boletaria")
    assert not set(HIDDEN) & set(load_zones_config())


def test_al_publicar_una_comarca_sus_mapas_llegan_al_servidor():
    fuera = (Path(__file__).resolve().parents[1] / ".dockerignore").read_text(encoding="utf-8")
    for zid, z in load_zones_config(include_hidden=True).items():
        assert (f"data/zones/{zid}/" in fuera) == z.hidden, zid


def test_el_chat_y_los_permisos_no_las_conocen():
    from boletus_madrid.geo import legal_official
    from boletus_madrid.recolector import context_builder, places

    places._index.cache_clear()
    context_builder._guides.cache_clear()
    legal_official._REFS = None
    assert not [p for hits in places._index()[0].values() for _, p in hits if p.get("z") in HIDDEN]
    assert not set(HIDDEN) & set(context_builder._guides())
    assert not [r for r in legal_official.load_legal_refs().values() if r.get("hidden_zone")]
    assert legal_official.load_legal_refs()["501"]["municipality"] == "Cantalojas"


def test_la_altitud_de_las_comarcas_de_la_app_no_cambia():
    assert all(z.elevation_shift_m == 0.0 for z in load_zones_config().values())
    capas = {k: np.array([[v]], np.float32) for k, v in dict(dem=700.0, slope_deg=8.0, fcc_pct=65.0, soil_ph=5.3, twi=7.0, northness=0.2, host_id=4.0).items()}
    edulis = load_species_profiles()["edulis"]
    # A 700 m en Guadarrama no hay edulis; en Ultzama, donde hace el fresco de los 1.330, sí
    assert compute_static_habitat(capas, edulis)["static_habitat"][0, 0] == 0
    assert compute_static_habitat(capas, edulis, elevation_shift_m=630)["static_habitat"][0, 0] > 0.5


@pytest.mark.parametrize("zid", HIDDEN)
def test_los_metros_que_se_suman_salen_del_clima(zid):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import build_zone

    assert round(build_zone.elevation_shift(zid), -1) == load_zones_config(include_hidden=True)[zid].elevation_shift_m
    assert json.load(gzip.open(DATA_DIR / "climate" / f"{zid}_2016_2025.json.gz"))["fields"][0] == "temp_2m_c"


@pytest.mark.parametrize("zid", NAVARRA)
def test_fuera_del_coto_no_se_dice_que_sea_libre(zid):
    d = np.load(DATA_DIR / "zones" / zid / "legal.npz")
    bosque = np.load(DATA_DIR / "zones" / zid / "forest.npz")["host_id"] > 0
    assert (d["legal_zone"][bosque] == 1).all()


def test_el_examen_suspendido_no_se_cuenta_como_aprobado():
    r = json.loads((DATA_DIR / "validation" / "navarra_ladera.json").read_text(encoding="utf-8"))
    assert r["aprueba"] is False and r["principal"]["ic95_personas"][0] < 0.5

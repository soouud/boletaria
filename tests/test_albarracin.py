"""Sierra de Albarracín: montada y oculta. Un solo permiso para los montes del parque micológico."""
from __future__ import annotations

from datetime import date
import json

import numpy as np
import pytest
import yaml

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_zones_config
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.permit_links import permit_plan

Z = "teruel_albarracin"
REFS = json.loads((CONFIG_DIR / "legal_refs_added.json").read_text(encoding="utf-8"))["refs"]


@pytest.fixture(scope="module")
def engine():
    return BoletusEngine(pilot_dir=DATA_DIR / "zones" / Z, cfg=load_zones_config(include_hidden=True)[Z])


def test_los_montes_son_los_del_mapa_de_la_guia():
    regla = yaml.safe_load((CONFIG_DIR / "permit_rules.yaml").read_text(encoding="utf-8"))[Z]
    montes = regla["permits"][0]["montes"]
    assert len(montes) == len(set(montes)) == 23
    assert not {12, 31} & set(montes)  # la guía solo pinta un trozo
    assert regla["unconfirmed"]["montes"] == [12]


def test_el_asistente_abre_la_venta_sin_prometer_el_dia():
    plan = permit_plan(REFS["601"], "2027-10-09", date(2027, 10, 8))
    assert plan["url"] == "https://micologiaalbarracin.es/permisos/" and plan["quota_kg"] == 5
    assert "para el" not in plan["button"] and "5 € un día" in plan["note"]
    assert permit_plan(REFS["602"], "2027-10-09", date(2027, 10, 8)) is None


def test_fuera_de_teruel_no_se_dice_que_sea_libre(engine):
    ref = np.rint(engine.static["legal_ref"]).astype(int)
    bosque = engine.static["host_id"] > 0.5
    en_teruel = np.isin(ref, (601, 602, 603, 604))
    assert (bosque & ~en_teruel).any()
    assert (np.rint(engine.static["legal_zone"])[bosque & ~en_teruel] == 1).all()


def test_el_boletus_va_con_la_roca_acida_y_la_altura_no_se_corrige(engine):
    nota = engine.evaluate(species="edulis", target_date="2027-10-20", scenario="climatology", use_live_weather=False)["final_suitability"]
    bosque, ph = engine.static["host_id"] > 0.5, engine.static["soil_ph"]
    assert np.median(nota[bosque & (ph < 5.6)]) > 0.35 and np.median(nota[bosque & (ph > 7)]) < 0.01
    assert engine.cfg.elevation_shift_m == 0.0

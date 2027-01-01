"""Sierra de Cameros: permisos leídos en las ordenanzas, la raya con Soria y lo que dice el chat un lunes."""
from __future__ import annotations

from pathlib import Path
import re

import numpy as np
import pytest

from boletus_madrid.account.store import AccountStore
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import places
from boletus_madrid.recolector.permits import covered_by_name
from boletus_madrid.recolector.service import RecolectorService

ROOT = Path(__file__).resolve().parents[1]
MONDAY = "2027-10-04"


@pytest.fixture(scope="module")
def eng():
    return MultiZoneEngine()


@pytest.fixture()
def ask(eng, tmp_path):
    service = RecolectorService(eng, AccountStore(tmp_path / "a.json"), usage_path=tmp_path / "u.json")

    def go(question, day=MONDAY, zone="rioja_cameros"):
        return service.chat(message=question, zone_id=zone, date_iso=day, species="edulis", scenario="climatology_10y",
                            use_live_weather=False, plan_override="guia", allow_llm=False)
    return go


def test_el_permiso_se_reconoce_como_viene_en_el_papel():
    for paper, coto in (("Ayuntamiento de Lumbreras", "Lumbreras de Cameros"), ("Ayuntamiento de El Rasillo", "El Rasillo de Cameros"),
                        ("Nieva de Cameros", "Nieva de Cameros"), ("Ayuntamiento de Villoslada de Cameros", "Villoslada de Cameros")):
        assert covered_by_name(paper) == [coto], paper
    assert covered_by_name("Nieva de Segovia") == []


def test_la_parte_de_soria_no_cierra_los_lunes(eng):
    e = eng.engines["rioja_cameros"]
    refs, code = load_legal_refs(), np.rint(e.static["legal_ref"]).astype(int)
    soria, rioja = np.isin(code, (587, 588, 589)), np.isin(code, [k for k in range(581, 594) if k not in (587, 588, 589)])
    assert soria.any() and not any(refs[str(k)]["closed_weekdays"] for k in (587, 588, 589))
    legal = e.legal_grid(MONDAY)
    assert (legal[rioja] == 0).all() and (legal[soria] == 1).all()


def test_un_lunes_no_se_propone_ningun_sitio_de_la_comarca(eng):
    s = eng.engines["rioja_cameros"].get_summary("edulis", MONDAY, scenario="climatology_10y", use_live_weather=False)
    assert s["closed_day"]["next_open"] == "2027-10-06" and not s["top_sectors"] and s["stats"]["optimal_harvestable_ha"] == 0


def test_el_chat_avisa_y_habla_del_primer_dia_que_se_puede(ask):
    r = ask("¿Cómo está el monte?")
    assert r["reply"].startswith("**El lunes 4 de octubre no se puede ir.**") and "miércoles 6 de octubre de 2027" in r["reply"]
    assert r["context_summary"]["date"] == "2027-10-06"
    r = ask("¿Puedo ir a Villoslada?")
    assert r["reply"].startswith("**El lunes 4 de octubre no se puede ir.**") and "Sí, pero necesitas permiso" in r["reply"] and "Máximo 6 kg" in r["reply"]


def test_montenegro_de_cameros_es_de_soria_y_un_lunes_se_puede(ask):
    r = ask("¿Puedo ir a Montenegro de Cameros?")["reply"]
    assert "no se puede ir" not in r and "lunes 4 de octubre" in r and "Pinares de Urbión" in r


def test_la_rioja_es_la_provincia_y_no_el_pico_la_rioja(ask):
    assert ask("¿Hay setas en La Rioja?", "2027-10-09", "guadarrama_lozoya")["context_summary"]["zone_id"] == "rioja_cameros"
    assert places.find_places("¿Puedo subir al Pico la Rioja?", "rioja_cameros")[0]["n"] == "Pico la Rioja"


def test_la_pagina_de_recolector_cuenta_lo_que_hay():
    html = (ROOT / "web/recolector_plus.html").read_text(encoding="utf-8")
    refs, index = load_legal_refs(), places._index()[0]
    known = len({id(p) for hits in index.values() for _, p in hits})
    shown = [v.replace(".", "") for v in re.findall(r'rp-cotos-stat-val">([\d.]+)</div>', html)]
    assert shown == [str(len(refs)), str(known)], (len(refs), known)
    assert f"{known:,}".replace(",", ".") + " lugares" in (ROOT / "web/qa.html").read_text(encoding="utf-8")

"""Días de la semana en que no se puede coger setas: lunes y martes en La Rioja, salvo festivos."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import re

import numpy as np
import pytest

from boletus_madrid import closed_days
from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.recolector import places

RIOJA = {"closed_weekdays": [0, 1], "region": "La Rioja"}
MONDAY, TUESDAY, WEDNESDAY = "2027-10-04", "2027-10-05", "2027-10-06"


@pytest.fixture
def eng(monkeypatch):
    """Pinares de Burgos con la regla de La Rioja puesta: ninguna comarca de la app la usa aún."""
    refs = load_legal_refs()
    for k in [k for k in refs if 520 <= int(k) < 550]:
        monkeypatch.setitem(refs, k, {**refs[k], **RIOJA})
    return BoletusEngine(pilot_dir=DATA_DIR / "zones" / "burgos_pinares", cfg=load_zones_config()["burgos_pinares"])


def test_lunes_y_martes_no_salvo_festivo():
    assert closed_days.closes(RIOJA, MONDAY) and closed_days.closes(RIOJA, TUESDAY) and not closed_days.closes(RIOJA, WEDNESDAY)
    assert not closed_days.closes(RIOJA, "2027-10-12")  # martes, fiesta nacional
    assert not closed_days.closes(RIOJA, "2026-06-09")  # martes, Día de La Rioja
    assert closed_days.closes(RIOJA, "2026-11-09")  # lunes, fiesta solo en Madrid
    assert not closed_days.closes({}, MONDAY)
    assert closed_days.next_open(RIOJA, MONDAY) == WEDNESDAY and closed_days.next_open(RIOJA, "2027-10-11") == "2027-10-12"
    assert closed_days.rule_words(RIOJA) == "En La Rioja no se puede coger setas los lunes ni los martes, salvo festivos"
    assert closed_days.easter(2027) == date(2027, 3, 28)


def test_solo_la_rioja_tiene_dias_cerrados_y_cameros_funciona_en_real():
    closed_refs = {int(k) for k, r in load_legal_refs().items() if r.get("closed_weekdays")}
    assert closed_refs and all(580 <= k < 600 for k in closed_refs), closed_refs
    cameros = BoletusEngine(pilot_dir=DATA_DIR / "zones" / "rioja_cameros", cfg=load_zones_config()["rioja_cameros"])
    assert cameros.closed_day(MONDAY) is not None
    assert cameros.closed_day(TUESDAY) is not None
    assert cameros.closed_day("2027-10-12") is None  # martes festivo nacional: abierto
    assert cameros.closed_day(WEDNESDAY) is None


def test_el_mapa_y_la_ficha_de_un_lunes(eng):
    usual = eng.legal_grid(WEDNESDAY)
    wood = (eng.static["host_id"] > 0.5) & np.isin(np.rint(eng.static["legal_ref"]), list(eng._weekday_refs()))
    assert (eng.legal_grid(MONDAY)[wood] == 0).all() and np.array_equal(eng.legal_grid(MONDAY, weekly=False), usual)
    r, c = np.argwhere(wood & (usual == 1))[0]
    info = eng.legal_info(r, c, MONDAY)
    assert info["closed_day"] and info["zone_id"] == 0 and info["next_open"] == WEDNESDAY and "miércoles 6 de octubre" in info["permit_note"]
    assert not eng.legal_info(r, c, WEDNESDAY).get("closed_day")


def test_la_curva_guarda_la_nota_pero_no_recomienda_un_dia_cerrado(eng):
    f = eng.forecast_evolution(species="edulis", base_date=MONDAY, days=10, scenario="autumn_bloom", use_live_weather=False)
    assert [d["date"] for d in f["days"] if d["closed"]] == [MONDAY, TUESDAY, "2027-10-11"]
    assert not f["peak_day"]["closed"] and f["days"][0]["max_suitability_pct"] > 0
    assert f["closed_day"]["next_open"] == WEDNESDAY


def test_improving_sectors_nunca_devuelve_un_dia_cerrado_como_peak_date(eng):
    """Incluso si el lunes cerrado tiene mayor idoneidad que los días abiertos, peak_date debe ser un día permitido."""
    res = eng.find_improving_sectors(species="edulis", base_date=MONDAY, days=10, scenario="autumn_bloom", use_live_weather=False, top_n=5)
    assert res["sectors"], "Debería devolver sectores candidatos"
    for s in res["sectors"]:
        assert eng.closed_day(s["peak_date"]) is None, f"Sector devolvió día cerrado: {s}"


def test_el_chat_lo_dice_primero_y_recuerda_el_permiso(eng):
    todo = np.ones((eng.grid.height, eng.grid.width), bool)
    acc = places.access_summary(eng, todo, MONDAY)
    assert "El primer día que se puede es el **miércoles 6 de octubre**" in places.closed_note(acc["closed"])
    assert places.headline(acc).startswith("**Los demás días:**") and acc["shares"]["coto"] > 0
    assert places.access_summary(eng, todo, WEDNESDAY)["closed"] is None


def test_el_movil_usa_los_mismos_festivos():
    ts = (Path(__file__).resolve().parents[1] / "mobile/src/utils/closedDays.ts").read_text(encoding="utf-8")
    fechas = {tuple(map(int, x)) for x in re.findall(r'"(\d\d)-(\d\d)"', ts)}
    assert fechas == closed_days.NATIONAL | closed_days.REGIONAL["La Rioja"]

"""El botón «Sacar el permiso»: abre la página donde se compra y, cuando el portal lo permite, en el día que se mira."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_zones_config
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.permit_links import DAYS_AHEAD, permit_link
from boletus_madrid.recolector import context_builder, dates

ROOT = Path(__file__).resolve().parents[1]
FRIDAY = date(2027, 10, 1)
REFS = load_legal_refs()
RASILLO, NIEVA, VILLOSLADA, SORIA = (REFS[k] for k in ("584", "585", "581", "521"))


@pytest.fixture
def cameros(monkeypatch):
    monkeypatch.setattr(dates, "today_madrid", lambda: FRIDAY)
    return BoletusEngine(pilot_dir=DATA_DIR / "zones" / "rioja_cameros", cfg=load_zones_config()["rioja_cameros"])


def test_el_dia_va_en_el_enlace_solo_si_el_portal_lo_vende():
    saturday = permit_link(RASILLO, "2027-10-02", FRIDAY)
    assert saturday == {"permit_url": "https://micocameros.com/carrito?a=27&f=1822478400", "permit_button": "Sacar el permiso para el sábado 2 de octubre"}
    assert permit_link(NIEVA, "2027-10-01", FRIDAY)["permit_url"].startswith("https://nievadecameros.com/solicitar_permiso?a=28&f=")
    general = {"permit_url": "https://micocameros.com/area-recoleccion", "permit_button": "Sacar el permiso"}
    # Ayer, un lunes cerrado y el sexto día: con la fecha puesta, el portal da una página de error
    for day in ("2027-09-30", "2027-10-04", "2027-10-07"):
        assert permit_link(RASILLO, day, FRIDAY) == general, day
    assert "f=" in permit_link(RASILLO, "2027-10-06", FRIDAY)["permit_url"] and DAYS_AHEAD == 5
    # Martes festivo: se puede ir, pero no está comprobado que el portal lo venda
    assert permit_link(RASILLO, "2027-10-12", date(2027, 10, 9)) == general


def test_sin_dia_cuando_hay_que_elegir_zona_o_rellenar_la_fecha():
    assert permit_link(VILLOSLADA, "2027-10-02", FRIDAY) == {
        "permit_url": "https://micocebollera.com/listado-areas-recoleccion.php", "permit_button": "Sacar el permiso"}
    assert permit_link(SORIA, "2027-10-02", FRIDAY)["permit_url"].endswith("/acotado/montes-de-soria/expedicion_permiso_online")


def test_cada_permiso_abre_algo_concreto_o_no_tiene_boton():
    buy = 0
    for code, ref in REFS.items():
        link = permit_link(ref, "2027-10-02", FRIDAY)
        if not ref.get("permit_tokens"):
            assert link == {}, code  # no se sabe de quién es: no se manda a comprar nada
            continue
        text = link.get("permit_button", "")
        assert text.startswith(("Sacar el permiso", "Ver ")) or ref["municipality"] == "Gavilanes" and not text, (code, text)
        if text.startswith("Sacar"):
            buy += 1
            assert link["permit_url"] not in ("https://www.micocyl.es", "https://www.micologiacyl.es", "https://permisos.micologiacyl.es"), code
    assert buy > 30
    assert not permit_link(REFS["2"], "2027-10-02", FRIDAY)["permit_button"].startswith("Sacar")  # Lozoya no vende por internet


def test_el_mapa_dice_lo_mismo_que_las_reglas():
    """legal_refs_added.json sale de permit_rules.yaml: si se cambia un enlace hay que volver a montar los permisos."""
    added = json.loads((CONFIG_DIR / "legal_refs_added.json").read_text(encoding="utf-8"))["refs"]  # también las ocultas
    for zone, rules in yaml.safe_load((CONFIG_DIR / "permit_rules.yaml").read_text(encoding="utf-8")).items():
        for p in rules["permits"]:
            ref = added[str(p["ref"])]
            assert ref["permit_url"] == (p.get("online") or p["source"]) and ref.get("permit_day_url") == p.get("online_day"), (zone, p["owner"])


def test_recolector_manda_al_mismo_sitio_que_la_ficha():
    urls = {r["municipality"]: r["permit_url"] for r in REFS.values() if r.get("permit_tokens")}
    for zone, owner in (("soria_pinar_grande", "Montes de Soria"), ("soria_urbion", "Pinares de Urbión"), ("avila_gredos", "Gredos (Micocyl)"),
                        ("segovia_montes", "Montes de Segovia (Micocyl)"), ("segovia_montes", "Montes de Valsaín (OAPN)"),
                        ("guadarrama_lozoya", "Rascafría"), ("guadarrama_lozoya", "Miraflores de la Sierra"), ("guadarrama_lozoya", "Lozoya")):
        assert urls[owner] in {c["portal"] for c in context_builder._guide(zone)["cotos"]}, owner



def test_recolector_tambien_pone_el_dia(monkeypatch):
    monkeypatch.setattr(dates, "today_madrid", lambda: FRIDAY)
    guide = next(c for c in context_builder._guide("rioja_cameros")["cotos"] if c["ref"] == "584")
    saturday = context_builder.on_day(guide, "2027-10-02")
    assert "f=1822478400" in saturday["portal"] and "ya lleva el día puesto" in saturday["steps"]
    assert context_builder.on_day(guide, "2027-10-09") == guide and "elige el día" in guide["steps"]


def test_la_ficha_del_punto_y_el_dia_cerrado(cameros):
    r, c = np.argwhere(np.rint(cameros.static["legal_ref"]) == 584)[0]
    info = cameros.legal_info(r, c, "2027-10-02")
    assert info["permit_button"] == "Sacar el permiso para el sábado 2 de octubre" and "f=1822478400" in info["permit_url"]
    monday = cameros.legal_info(r, c, "2027-10-04")
    assert monday["closed_day"] and "permit_button" not in monday
    assert "permit_day_url" not in info and "permit_day_url" not in monday


def test_la_web_y_el_movil_pintan_el_boton():
    from boletus_madrid.permit_links import permit_plan

    web = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    assert 'class="legal-buy" href="${escapeRecHtml(safePermitUrl)}" target="_blank" rel="noopener noreferrer"' in web and "${buyHtml}" in web
    # A closed weekday in La Rioja must never produce an online permit_plan
    assert permit_plan(REFS["581"], "2027-10-04", date(2027, 10, 4)) is None
    assert permit_plan(REFS["581"], "2027-10-06", date(2027, 10, 4)) is not None
    phone = (ROOT / "mobile" / "src" / "screens" / "MapScreen.tsx").read_text(encoding="utf-8")
    assert "Linking.openURL(buyPermitUrl)" in phone and "  Linking,\n" in phone

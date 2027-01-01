"""El plan de negocio, su hoja de cálculo y la página de inversores dicen lo mismo."""
from __future__ import annotations

import json
import re
import sys
from html import unescape
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import generate_business_plan as plan  # noqa: E402

DATOS = json.loads(plan.NUMEROS.read_text(encoding="utf-8"))


def _texto(html: str) -> str:
    html = re.sub(r"<style.*?</style>|data:[^\"')]+", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


def test_los_numeros_guardados_son_los_de_la_hoja():
    pytest.importorskip("openpyxl")
    supuestos, de_la_hoja = plan.leer_hoja()
    datos = plan.calcular(supuestos)
    plan.comprobar(datos, de_la_hoja)
    assert json.loads(json.dumps(datos)) == DATOS, "Vuelve a ejecutar scripts/generate_business_plan.py"


def test_la_pagina_de_inversores_dice_lo_mismo_que_el_plan():
    pagina = _texto((RAIZ / "web" / "negocio.html").read_text(encoding="utf-8"))
    eq, esc = DATOS["equilibrio"], DATOS["escenarios"]
    for cifra in (f"{eq['clientes']['cuota_reducida']} Clientes al año", f"{eq['clientes']['cuota_normal']} cuando acabe",
                  f"{eq['para_ganar_al_mes']['300']} Clientes para ganar 300 €",
                  plan.eur(eq["gasto"]["cuota_reducida"]), plan.eur(eq["gasto"]["cuota_normal"]),
                  f"~{plan.eur(-esc['Central'][0]['resultado'])}", plan.eur(DATOS["si_no_se_vende_nada_en_2027"]),
                  f"{eq['fundadores_si_llegan_solos']} Fundadores"):
        assert cifra in pagina, cifra
    for anios in esc.values():
        assert plan.eur(anios[2]["ingresos"], 100) in pagina and plan.eur(anios[2]["acumulado"]) in pagina


def test_los_precios_son_los_de_la_web():
    s = DATOS["supuestos"]
    planes = _texto((RAIZ / "web" / "planes.html").read_text(encoding="utf-8"))
    for precio in (f"{s['pro']:.2f} €".replace(".", ","), f"{s['pase']:.2f} €".replace(".", ","), f"{s['fundadores']} €"):
        assert precio in planes, precio


def test_el_plan_antiguo_no_vuelve():
    texto = _texto(plan.construir_html(DATOS))
    vigente = texto[:texto.index("Lo que ya no vale Hay")]
    for frase in ("298.000", "145 entidades", "Amazon", "modelo validado", "restaurantes", "Pro+"):
        assert frase not in vigente, frase
    pdfs = {p.name for p in plan.SALIDA.parent.glob("Boletaria_06_*.pdf")}
    assert pdfs == {plan.SALIDA.name}
    assert not (RAIZ / "web" / "docs" / "boletaria_plan_negocio.pdf").exists()

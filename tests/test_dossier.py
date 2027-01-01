"""El dosier técnico: existe, es uno solo y no dice lo que ya sabemos que no es cierto."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "web" / "docs"
sys.path.insert(0, str(RAIZ / "scripts"))

import generate_dossier  # noqa: E402


@pytest.fixture(scope="module")
def texto() -> str:
    html = generate_dossier.construir_html()
    html = re.sub(r"<style>.*?</style>|data:[^\"')]+", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_hay_un_solo_dosier_y_esta_enlazado():
    assert (DOCS / "boletaria_dosier_tecnologia.pdf").read_bytes()[:4] == b"%PDF"
    assert not list(DOCS.glob("boletaria_paper_*.pdf"))
    assert "boletaria_dosier_tecnologia.pdf" in (RAIZ / "web" / "ayuda_modelo.html").read_text(encoding="utf-8")


def test_la_pagina_dice_los_mismos_estudios_que_el_dosier():
    n = sum(len(list(c[3]())) for c in generate_dossier.CAPITULOS)
    pagina = (RAIZ / "web" / "ayuda_modelo.html").read_text(encoding="utf-8")
    assert pagina.count(f"{n} estudios") == 2


def test_no_nombra_proveedores_ni_detalles_internos(texto):
    """AGENTS.md, apartado 2."""
    for palabra in ("AEMET", "ERA5", "Open-Meteo", "ECMWF", "AIFS", "GBIF", "iNaturalist", "Cesefor", "Micocyl", "EFFIS", "Sentinel",
                    "Copernicus", "Gemini", "Supabase", "SigLIP", "ConvNeXt", "FungiTastic", "τ"):
        assert palabra.lower() not in texto.lower(), palabra


def test_no_repite_lo_que_se_ha_retirado(texto):
    """Cada frase antigua solo puede salir en «Qué ya no decimos»."""
    vigente = texto[:texto.index("Qué ya no decimos")]
    for frase in ("99,5 %", "94 %", "−48 %", "0 bytes", "nunca salen de tu móvil", "8 comarcas", "59 %"):
        assert frase not in vigente, frase
    assert "No reconoce las Amanitas mortales" in re.sub(r"\s+", " ", vigente)


def test_lo_que_se_afirma_sale_de_los_estudios(texto):
    import estudios

    boletus = estudios._json("boletus_when_blend")["citas"]
    hoy, calendario = (estudios.de100(boletus["modernas boletus temporada"][k]) for k in ("mezcla_ahora", "calendario"))
    assert f"{hoy} frente a {calendario} de cada 100" in texto
    helada = estudios._json("frost_correction_study")
    assert f"{helada['nueva, en días no vistos']['heladas_detectadas_pct']} de cada 100 frente a " \
           f"{helada['sin corrección']['heladas_detectadas_pct']}" in texto


def test_el_pdf_de_sostenibilidad_no_repite_lo_corregido():
    codigo = (RAIZ / "scripts" / "generate_commitment_paper.py").read_text(encoding="utf-8")
    for frase in ("zero-leak", "bayesiano cifrado", "-75 a -90", "0 kg en PNSG", "Ultzama", "Albarracín", "FungiTastic", "Morcuera",
                  "calibrado (año 0"):
        assert frase not in codigo, frase
    assert "no reconoce las Amanitas mortales" in codigo and "Castilla-La Mancha" in codigo


def test_la_pagina_dice_las_paginas_del_pdf():
    pypdf = pytest.importorskip("pypdf")
    n = len(pypdf.PdfReader(str(DOCS / "boletaria_dosier_tecnologia.pdf")).pages)
    assert f"{n} páginas · 39 estudios" in (RAIZ / "web" / "ayuda_modelo.html").read_text(encoding="utf-8")


def test_cada_estudio_explica_lo_que_se_hizo():
    """Se pidió que se entienda cada estudio: por qué se miró, los pasos, el resultado y qué cambia o qué falta."""
    for capitulo in generate_dossier.CAPITULOS:
        for e in capitulo[3]():
            cuerpo = e["cuerpo"]
            partes = [cuerpo.find(x) for x in ("Por qué se miró.", "Qué se hizo", "Qué salió.")]
            assert -1 < partes[0] < partes[1] < partes[2], e["pregunta"]
            assert "<b>En la app.</b>" in cuerpo or "<b>Hasta dónde llega.</b>" in cuerpo, e["pregunta"]
            assert cuerpo.count("<li>") >= 2, e["pregunta"]

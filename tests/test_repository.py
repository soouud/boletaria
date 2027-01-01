"""El repositorio de citas: que nada no comercial se cuele, que no haya personas y que todo esté clasificado."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1] / "data" / "repositorio"
LIBRES = sorted((REPO / "citas").glob("libres_*.csv"))


def leer(ruta: Path) -> list:
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def libres() -> list:
    return [x for p in LIBRES for x in leer(p)]


@pytest.fixture(scope="module")
def examen() -> list:
    return leer(REPO / "citas" / "solo_examen_ids.csv")


def test_solo_hay_licencias_que_dejan_entrenar(libres):
    assert len(LIBRES) == 3 and len(libres) > 19000
    assert {x["licencia"] for x in libres} == {"CC0", "CC BY"}


def test_de_las_no_comerciales_solo_se_guarda_el_numero(examen):
    assert len(examen) > 30000
    assert not {"lat", "lon", "fecha", "especie"} & set(examen[0])


def test_las_de_inaturalist_van_aparte(libres):
    """Sus condiciones prohíben entrenar modelos comerciales. Hasta que lo mire un abogado, no se mezclan."""
    fuentes = {f["fuente"]: f["titulo"] for f in leer(REPO / "citas" / "fuentes_gbif.csv")}
    assert not any("inaturalist" in fuentes[x["fuente"]].lower() for x in libres)
    duda = leer(REPO / "citas" / "en_duda_inaturalist.csv")
    assert duda and all("inaturalist" in fuentes[x["fuente"]].lower() for x in duda)
    assert not {x["gbif_id"] for x in duda} & {x["gbif_id"] for x in libres}


def test_ninguna_cita_sirve_a_la_vez_para_aprender_y_para_examinar(libres, examen):
    ids = [x["gbif_id"] for x in libres]
    assert len(ids) == len(set(ids))
    assert not set(ids) & {x["gbif_id"] for x in examen}


def test_no_hay_personas_ni_sitios_exactos(libres):
    assert not {"autor", "observador", "recorded_by", "recordedBy", "notas"} & set(libres[0])
    assert all(re.fullmatch(r"-?\d+(\.\d{1,2})?", x[k]) for x in libres for k in ("lat", "lon"))


def test_todo_esta_clasificado(libres, examen):
    grupos = {s["grupo"] for s in leer(REPO / "setas.csv")}
    comarcas = {c["comarca"] for c in leer(REPO / "comarcas.csv")} | {""}
    fuentes = {f["fuente"]: f for f in leer(REPO / "citas" / "fuentes_gbif.csv")}
    for x in libres + examen:
        assert x["grupo"] in grupos and x["comarca"] in comarcas and x["nivel"] in "ABCD" and x["fuente"] in fuentes, x
    # La licencia CC BY obliga a decir de quién es
    assert all(fuentes[x["fuente"]]["titulo"] and fuentes[x["fuente"]]["entidad"] for x in libres)
    for x in libres:
        assert bool(re.fullmatch(r"\d{4}-\d\d-\d\d", x["fecha"])) == (x["nivel"] != "D" or bool(x["fecha"])), x


def test_el_resumen_cuadra(libres, examen):
    r = json.loads((REPO / "citas" / "resumen.json").read_text(encoding="utf-8"))
    assert sum(z["libres"] for z in r["totales"].values()) == len(libres)
    assert r["totales"]["espana"]["solo_examen"] == len(examen)
    assert set(r["por_comarca"]) == {c["comarca"] for c in leer(REPO / "comarcas.csv")}


def test_cada_candidata_tiene_su_ficha_de_permisos():
    fichas = leer(REPO / "permisos.csv")
    candidatas = {c["comarca"] for c in leer(REPO / "comarcas.csv") if c["en_la_app"] == "0"}
    # Cameros ya está en la app y conserva sus fichas
    assert candidatas <= {f["comarca"] for f in fichas} <= {c["comarca"] for c in leer(REPO / "comarcas.csv")}
    for f in fichas:
        assert f["comprobado"] in ("pagina_oficial", "norma_leida", "extracto_oficial", "prensa", "sin_comprobar"), f
        # Lo que se da por comprobado tiene que poder volver a abrirse
        assert f["enlace"].startswith("http") or f["comprobado"] in ("prensa", "sin_comprobar", "extracto_oficial", "norma_leida"), f
    # En La Rioja no se puede los lunes ni los martes: es la trampa que más cuesta ver
    assert all("lunes y martes" in f["dias_y_zonas"] for f in fichas if f["comarca"] in ("cameros", "ezcaray"))
    # En Cataluña el monte particular nunca es «libre»
    assert not [f for f in fichas if f["comarca"] in ("bergueda", "ripolles", "solsones", "cerdanya", "montseny", "ports") and f["permiso"] == "no"]

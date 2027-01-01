#!/usr/bin/env python3
"""Monta `data/repositorio/`: citas de setas de toda España, clasificadas por seta, sitio, calidad y licencia.

Pasos (sin decir ninguno, hace los dos):
  bajar    Pide a GBIF las citas de las setas de `setas.csv` y las deja en data/raw/repositorio/, fuera de git.
           España y Andorra, Portugal y el sur de Francia (42–46 N, 2 O–8 E). Lo ya bajado no se repite.
  montar   Las clasifica y escribe las tablas.

Qué se guarda de cada cita depende de su licencia:
  CC0 y CC BY   La cita entera, en `citas/libres_*.csv`. Se puede usar para entrenar, con crédito a su autor.
  iNaturalist   Sus condiciones prohíben entrenar modelos comerciales con sus datos, también los CC0 y CC BY. No está claro
                si eso alcanza a lo que reparte GBIF: van aparte, en `citas/en_duda_inaturalist.csv`, y no se entrena con ellas.
  CC BY-NC      Solo su número de GBIF y su clasificación, en `citas/solo_examen_ids.csv`. Para examinar, nunca para ajustar.
Nunca se guardan nombres de personas, y el sitio se redondea a 0,01° (1 km).

Uso:  python3 scripts/build_repository.py [bajar] [montar] [--rehacer]
"""

from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
import json
import math
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT / "data" / "repositorio"
RAW = ROOT / "data" / "raw" / "repositorio"
API = "https://api.gbif.org/v1/"
# Fuera quedan las muestras de ADN del suelo (MATERIAL_SAMPLE): dicen que hay micelio, no que saliera una seta
TIPOS = {"HUMAN_OBSERVATION": "observacion", "PRESERVED_SPECIMEN": "herbario", "OCCURRENCE": "base_de_datos", "MATERIAL_CITATION": "publicacion"}
ZONAS = {
    "espana": dict(country=["ES", "AD"]),
    "portugal": dict(country="PT"),
    "sur_de_francia": dict(country="FR", decimalLatitude="42,46", decimalLongitude="-2,8"),
}
CAMPOS = ("key", "species", "eventDate", "year", "month", "day", "decimalLatitude", "decimalLongitude", "coordinateUncertaintyInMeters",
          "basisOfRecord", "license", "datasetKey", "gadm", "identificationVerificationStatus", "informationWithheld")
INATURALIST = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"
COLUMNAS = ("grupo", "especie", "fecha", "anio", "mes", "lat", "lon", "precision_m", "nivel", "dudas", "tipo", "validada", "comunidad",
            "provincia", "comarca", "licencia", "fuente", "gbif_id")
COLUMNAS_EXAMEN = ("grupo", "anio", "mes", "nivel", "validada", "comunidad", "comarca", "fuente", "gbif_id")
RADIO_KM = 22.0


def leer(nombre: str) -> list:
    with (REPO / nombre).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def escribir(nombre: str, columnas, filas) -> None:
    with (REPO / nombre).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, columnas, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(filas)


def pedir(ruta: str, **q) -> dict:
    url = f"{API}{ruta}?{urllib.parse.urlencode(q, doseq=True)}"
    for intento in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-urllib"}), timeout=60) as r:
                return json.load(r)
        except OSError:
            if intento == 3:
                raise
            time.sleep(3 * (intento + 1))
    raise AssertionError


# ── bajar ────────────────────────────────────────────────────────────────────

def bajar(rehacer: bool = False) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    grupos = defaultdict(list)
    for s in leer("setas.csv"):
        grupos[s["grupo"]].append(int(s["gbif_taxon"]))

    def pagina(tarea) -> int:
        grupo, zona, desde = tarea
        destino = RAW / f"{grupo}_{zona}_{desde}.json"
        if destino.exists() and not rehacer:
            return json.loads(destino.read_text())["n"]
        r = pedir("occurrence/search", taxonKey=sorted(set(grupos[grupo])), basisOfRecord=list(TIPOS), occurrenceStatus="PRESENT",
                  hasCoordinate="true", hasGeospatialIssue="false", limit=300, offset=desde, **ZONAS[zona])
        destino.write_text(json.dumps({"n": r["count"], "r": [{k: x.get(k) for k in CAMPOS} for x in r["results"]]}))
        return r["count"]

    with ThreadPoolExecutor(5) as ex:
        primeras = [(g, z, 0) for g in grupos for z in ZONAS]
        totales = list(ex.map(pagina, primeras))
        list(ex.map(pagina, [(g, z, d) for (g, z, _), n in zip(primeras, totales) for d in range(300, n, 300)]))
    print(f"{sum(totales)} citas en {len(list(RAW.glob('*_[0-9]*.json')))} ficheros")


# ── montar ───────────────────────────────────────────────────────────────────

def licencia(x) -> str:
    s = str(x or "").lower()
    if "publicdomain/zero" in s or s == "cc0_1_0":
        return "CC0"
    if "/by/" in s or s == "cc_by_4_0":
        return "CC BY"
    return "CC BY-NC" if "nc" in s else "SIN LICENCIA"


def clasificar(r: dict) -> dict:
    """Fecha, sitio y para qué sirve la cita. Nivel A: cuándo y dónde. B y C: cuándo. D: solo que allí la hay."""
    dudas = []
    dias = {p[:10] for p in str(r.get("eventDate") or "").split("/") if p}
    fecha = dias.pop() if len(dias) == 1 else ""
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", fecha) or not r.get("day"):
        fecha = ""
        dudas.append("sin_dia")
    elif fecha[5:] == "01-01":  # casi siempre quiere decir «solo sabemos el año»
        fecha = ""
        dudas.append("uno_de_enero")
    precision = r.get("coordinateUncertaintyInMeters")
    precision = int(round(precision)) if precision is not None and precision > 0 else None
    if precision is None:
        dudas.append("precision_desconocida")
    if "ncertainty increased" in str(r.get("informationWithheld") or ""):
        dudas.append("sitio_difuminado")
    if not fecha or (precision or 0) > 25000:
        nivel = "D"
    elif precision is None or precision > 5000:
        nivel = "C"
    else:
        nivel = "A" if precision <= 250 else "B"
    return dict(fecha=fecha, anio=r.get("year") or "", mes=r.get("month") or "", precision_m="" if precision is None else precision,
                nivel=nivel, dudas="+".join(dudas))


def validada(r: dict) -> str:
    """Quién dijo qué seta era. Un ejemplar guardado se puede volver a mirar; una cita sin más, no."""
    if r["basisOfRecord"] == "PRESERVED_SPECIMEN":
        return "ejemplar"
    if r["datasetKey"] == INATURALIST:
        return "comunidad"
    s = str(r.get("identificationVerificationStatus") or "").lower()
    if "expert" in s or s in ("verified", "certain - très probable"):
        return "experto"
    if "automated" in s:
        return "automatica"
    if "probable" in s:
        return "probable"
    return "dudosa" if "douteux" in s else "no_consta"


def comarca_de(lat: float, lon: float, comarcas: list) -> str:
    """La comarca estudiada más cercana, si su centro está a menos de 22 km."""
    d, quien = min((math.hypot((lat - float(c["lat"])) * 111.2, (lon - float(c["lon"])) * 111.2 * math.cos(math.radians(lat))), c["comarca"]) for c in comarcas)
    return quien if d <= RADIO_KM else ""


def montar() -> None:
    comarcas = leer("comarcas.csv")
    filas, vistos = defaultdict(list), set()
    for f in sorted(RAW.glob("*_[0-9]*.json")):
        grupo, zona = re.fullmatch(r"(.+)_(espana|portugal|sur_de_francia)_\d+", f.stem).groups()
        for r in json.loads(f.read_text())["r"]:
            if r["key"] in vistos:
                continue
            vistos.add(r["key"])
            lat, lon = round(r["decimalLatitude"], 2), round(r["decimalLongitude"], 2)
            g = r.get("gadm") or {}
            filas[zona].append(dict(
                clasificar(r), grupo=grupo, especie=r.get("species") or "", lat=lat, lon=lon, tipo=TIPOS[r["basisOfRecord"]],
                comunidad=(g.get("level1") or {}).get("name", ""), provincia=(g.get("level2") or {}).get("name", ""),
                comarca=comarca_de(r["decimalLatitude"], r["decimalLongitude"], comarcas) if zona == "espana" else "",
                licencia=licencia(r.get("license")), validada=validada(r), gbif_id=r["key"], _d=r["datasetKey"]))

    # La misma seta, el mismo día y en el mismo kilómetro es la misma cita, aunque la publiquen dos bases.
    # Se queda la de mejor licencia (las de iNaturalist, después de las demás libres), y así ninguna cita libre está también en el examen.
    orden = {"CC0": 0, "CC BY": 1, "CC BY-NC": 3, "SIN LICENCIA": 4}
    puesto = lambda x: 2 if x["_d"] == INATURALIST and orden[x["licencia"]] < 2 else orden[x["licencia"]]
    repetidas = 0
    for zona, fs in filas.items():
        fs.sort(key=lambda x: (puesto(x), x["nivel"], x["gbif_id"]))
        claves, quedan = set(), []
        for x in fs:
            k = (x["grupo"], x["especie"], x["fecha"], x["lat"], x["lon"]) if x["fecha"] else (x["gbif_id"],)
            if k in claves:
                repetidas += 1
                continue
            claves.add(k)
            quedan.append(x)
        filas[zona] = quedan

    codigos = {}
    todas = [x for fs in filas.values() for x in fs]
    for d, _ in Counter(x["_d"] for x in todas).most_common():
        codigos[d] = f"g{len(codigos) + 1:03d}"
    for x in todas:
        x["fuente"] = codigos[x["_d"]]
    clave = lambda x: (x["grupo"], x["fecha"] or str(x["anio"]), x["gbif_id"])
    for zona, fs in filas.items():
        escribir(f"citas/libres_{zona}.csv", COLUMNAS, sorted((x for x in fs if cajon(x) == "libres"), key=clave))
    escribir("citas/en_duda_inaturalist.csv", COLUMNAS, sorted((x for x in todas if cajon(x) == "en_duda"), key=clave))
    # Fuera de España ya sobran citas libres: del examen solo se guardan las de aquí
    examen = [x for x in filas["espana"] if cajon(x) == "solo_examen"]
    escribir("citas/solo_examen_ids.csv", COLUMNAS_EXAMEN, sorted(examen, key=lambda x: (x["grupo"], x["gbif_id"])))
    fuentes(codigos, todas, {id(x) for x in examen})
    resumen(filas, repetidas)


def cajon(x: dict) -> str:
    if x["licencia"] not in ("CC0", "CC BY"):
        return "solo_examen" if x["licencia"] == "CC BY-NC" else "sin_licencia"
    return "en_duda" if x["_d"] == INATURALIST else "libres"


def fuentes(codigos: dict, todas: list, examen: set) -> None:
    """Quién publica cada cita. La licencia CC BY obliga a citarlo."""
    fichas = RAW / "fuentes.json"
    saben = json.loads(fichas.read_text()) if fichas.exists() else {}
    faltan = [d for d in codigos if d not in saben]

    def ficha(d):
        x = pedir(f"dataset/{d}")
        o = pedir(f"organization/{x['publishingOrganizationKey']}")
        return d, dict(titulo=x.get("title", ""), entidad=o.get("title", ""), pais=o.get("country", ""), doi=x.get("doi", ""))

    with ThreadPoolExecutor(5) as ex:
        saben.update(ex.map(ficha, faltan))
    fichas.write_text(json.dumps(saben, ensure_ascii=False))
    por = defaultdict(Counter)
    for x in todas:
        k = cajon(x)
        por[x["_d"]][k if k != "solo_examen" or id(x) in examen else "no_guardadas"] += 1
        if x["licencia"] in ("CC0", "CC BY"):
            por[x["_d"]][x["licencia"]] += 1
    escribir("citas/fuentes_gbif.csv", ("fuente", "titulo", "entidad", "pais", "libres", "en_duda", "solo_examen", "licencia", "doi", "dataset"), [
        dict(saben[d], fuente=c, dataset=d, libres=por[d]["libres"], en_duda=por[d]["en_duda"], solo_examen=por[d]["solo_examen"],
             licencia=" y ".join([k for k in ("CC0", "CC BY") if por[d][k]] + ["CC BY-NC"] * bool(por[d]["solo_examen"])))
        for d, c in codigos.items() if por[d]["libres"] or por[d]["en_duda"] or por[d]["solo_examen"]])


def resumen(filas: dict, repetidas: int) -> None:
    clase = {s["grupo"]: s["clase"] for s in leer("setas.csv")}
    def cuenta(fs, campo) -> dict:
        t = defaultdict(Counter)
        for x in fs:
            t[x[campo] or "sin asignar"][cajon(x)] += 1
        return {k: {c: v[c] for c in ("libres", "en_duda", "solo_examen")} for k, v in sorted(t.items(), key=lambda kv: -sum(kv[1].values()))}

    es = filas["espana"]
    boletos = {"edulis", "pinophilus", "aereus", "reticulatus"}
    por_comarca = {}
    for c in leer("comarcas.csv"):
        fs = [x for x in es if x["comarca"] == c["comarca"]]
        sirve = [x for x in fs if x["nivel"] in "ABC" and int(x["anio"] or 0) >= 2010]  # de 2010 en adelante hay tiempo de estaciones
        n = lambda gs, niveles="ABC": sum(x["grupo"] in gs and x["nivel"] in niveles for x in sirve)
        por_comarca[c["comarca"]] = dict(
            todas=len(fs), libres=sum(cajon(x) == "libres" for x in fs), boletus=n(boletos), niscalo=n({"niscalo"}), cardo=n({"cardo"}),
            boletus_precisas=n(boletos, "A"), niscalo_precisas=n({"niscalo"}, "A"),
            otonos=len({x["anio"] for x in sirve if x["grupo"] in boletos | {"niscalo"}}),
            otras_setas=dict(Counter(x["grupo"] for x in fs if clase[x["grupo"]] == "candidata").most_common(5)))
    d = dict(generado=date.today().isoformat(), repetidas_quitadas=repetidas,
             totales={z: dict(Counter(map(cajon, fs))) for z, fs in filas.items()},
             espana_por_nivel=cuenta(es, "nivel"), espana_por_validacion=cuenta(es, "validada"), espana_por_comunidad=cuenta(es, "comunidad"), espana_por_seta=cuenta(es, "grupo"),
             por_comarca=por_comarca)
    (REPO / "citas" / "resumen.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: d[k] for k in ("totales", "espana_por_nivel", "repetidas_quitadas")}, ensure_ascii=False))


if __name__ == "__main__":
    pasos = [a for a in sys.argv[1:] if not a.startswith("--")] or ["bajar", "montar"]
    for paso in pasos:
        {"bajar": lambda: bajar("--rehacer" in sys.argv), "montar": montar}[paso]()

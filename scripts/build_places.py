#!/usr/bin/env python3
"""Genera el índice de lugares que entiende el chat de Recolector+: `config/places.json` y `data/zones/*/places.npz`.

Solo fuentes oficiales:
  - Comunidad de Madrid (IDEM): topónimos y límites municipales.
  - Junta de Castilla y León (IDECyL): rótulos de los mapas 1:5.000 y 1:10.000, puertos, embalses y lagunas,
    montes de utilidad pública y límites municipales.
Municipios, montes y embalses se guardan como superficie (places.npz); el resto, como un punto.
La situación legal NO se guarda aquí: el chat la lee en cada consulta del mapa legal y del de incendios.

Uso:  pip install rasterio requests && PYTHONPATH=src python3 scripts/build_places.py        (--refresh vuelve a descargar)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
import requests
from scipy.ndimage import distance_transform_edt

from boletus_madrid.config import DATA_DIR, load_regional_zones
from boletus_madrid.geo.crs import utm30n_to_wgs84
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.geo.legal_official import load_legal_refs
from boletus_madrid.recolector.places import PLACES_PATH, core_key, norm_text

RAW = DATA_DIR / "raw" / "places_oficial"
IDEM = "https://idem.comunidad.madrid/geoidem/wfs"
IDECYL = "https://idecyl.jcyl.es/geoserver/wfs"
PROVINCES = ("Madrid", "Ávila", "Segovia", "Soria")
WATER_BUFFER_M = 800.0
# Muy conocidos y fuera del mapa: sin ellos, «La Pedriza» daría otro paraje con el mismo nombre
FAMOUS_OUTSIDE = (("La Pedriza", "Madrid"), ("Cuelgamuros", "Madrid"), ("Monte Abantos", "Madrid"), ("Abantos", "Madrid"),
                  ("Bosque de la Herrería", "Madrid"), ("Cañón del Río Lobos", "Soria"), ("Hayedo de Tejera Negra", "Guadalajara"),
                  ("Puerto de Cotos", "Madrid"))  # Cotos cae en el hueco entre dos comarcas
# Vías, límites y servicios: no son sitios a los que ir a por setas
NOT_A_PLACE = re.compile(
    r"^(camino|calle|carretera|ctra|autov|autop|cordel|colada|vereda|ca[nñ]ada|cordal|senda|pista|gr |travesia|avenida|plaza|"
    r"arroyo|rio |canal |acequia|barranco del? |cortafuego|linea|t ?m |term|kilomet|km|k \d|provincia|comunidad|poligono|"
    r"centro |colegio|instituto|hotel|hostal|restaurante|gasolinera|cementerio|depuradora|subestacion|urbanizacion|edificio|"
    r"campo de futbol|piscina|punto limpio|estacion|apeadero|parking|aparcamiento|consultorio|ayuntamiento|depresion|finca |"
    r"iglesia|central |polideportivo|museo|residencia|club |parque empresarial|transformador|deposito|antena|v g |p a )")


def _get(name: str, refresh: bool, url: str, layer: str, **extra) -> list:
    path = RAW / f"{name}.json"
    if refresh or not path.exists():
        r = requests.get(url, timeout=280, params=dict(
            service="WFS", version="2.0.0", request="GetFeature", typeNames=layer, outputFormat="application/json",
            srsName="EPSG:25830", **extra))
        r.raise_for_status()
        d = r.json()
        if d.get("numberMatched") not in (None, "unknown", len(d["features"])):
            raise RuntimeError(f"{name}: descarga incompleta")
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(d), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def tidy(raw: str) -> str:
    """«BURGUILLO, EL» → «El Burguillo»; «Fuente delPico» → «Fuente del Pico»."""
    s = re.sub(r"([a-záéíóúñ])([A-ZÁÉÍÓÚÑ])", r"\1 \2", re.sub(r"\s+", " ", str(raw or "")).strip(" ,."))
    m = re.match(r"^(.*), ?((?:puerto|alto|collado)(?: del?)?(?: las?| los)?|el|la|los|las)$", s, re.I)
    if m:
        s = f"{m.group(2)} {m.group(1)}"
    if s.isupper():
        s = s.title()
    s = re.sub(r"\b(De|Del|La|Las|Los|El|Y|O)\b", lambda k: k.group(0).lower(), s)
    return s[:1].upper() + s[1:]


_GENERIC_SINGLE_WOOD = frozenset({
    "hayedo", "pinar", "robledal", "melojar", "encinar", "castanar", "bosque", "monte", "sierra", "dehesa", "prado",
})


def usable(name: str, whole_label: bool = True) -> bool:
    k = norm_text(name)
    words = k.split()
    if len(k) < 4 or re.search(r"\d", k) or NOT_A_PLACE.match(k + " ") or sum(len(w) == 1 for w in words) > 1:
        return False
    if len(words) == 1 and words[0] in _GENERIC_SINGLE_WOOD:
        return False
    if words[-1] in {"de", "del", "la", "las", "los", "el", "y", "o", "a"}:
        return False
    # El 1:10.000 parte algunos rótulos en trozos: ahí solo valen los que tienen varias palabras y empiezan bien
    return whole_label or (len(words) > 1 and name[0].isupper() and words[0] not in {"de", "del", "y", "o"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    refresh = ap.parse_args().refresh
    zones = load_regional_zones()
    refs = load_legal_refs()
    grids = {}
    for zid in zones:
        grids[zid] = load_raster_stack(DATA_DIR / "zones" / zid)

    x0 = min(g.min_x for g, _ in grids.values()); x1 = max(g.max_x for g, _ in grids.values())  # noqa: E702
    y0 = min(g.min_y for g, _ in grids.values()); y1 = max(g.max_y for g, _ in grids.values())  # noqa: E702

    def bbox(g):
        return f"{g.min_x},{g.min_y},{g.max_x},{g.max_y},EPSG:25830"

    jobs = {"mad_topo": (IDEM, "Comun:IDEM_TOPONIMO", {}), "mad_muni": (IDEM, "Comun:IDEM_V_MUNICIPIOS", {}),
            "cyl_puertos": (IDECYL, "viascomunicacion:carr_cyl_puertos", {}),
            "cyl_muni": (IDECYL, "limites:limites_cyl_municipios",
                         {"cql_filter": "n_prov IN ('Ávila','Segovia','Soria','Burgos')"})}
    for zid, (g, _) in grids.items():
        for key, layer in (("montes", "montes:montes_cyl_mup_vw"), ("agua", "hidrografia:hidro_cyl_masas"),
                           ("t10", "mapacyl:mapacyl10_toponimi_p"), ("t5u", "mapacyl:mapacyl5_uniadmin_t"),
                           ("t5h", "mapacyl:mapacyl5_hidrogra_t")):
            jobs[f"{key}_{zid}"] = (IDECYL, layer, {"bbox": bbox(g)})
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(lambda kv: _get(kv[0], refresh, kv[1][0], kv[1][1], **kv[1][2]), jobs.items())))

    munis = [(tidy(f["properties"]["DSMUNICIPIO_ORI"]), "Madrid", f["geometry"]) for f in got["mad_muni"]]
    munis += [(tidy(f["properties"]["n_mun"]), f["properties"]["n_prov"], f["geometry"]) for f in got["cyl_muni"]]
    munis = [(re.sub(r"^(.*) \((.*)\)$", r"\2 \1", n), p, g) for n, p, g in munis if g]

    def xy(f):
        c = f["geometry"]["coordinates"]
        while isinstance(c[0], list):
            c = c[0]
        return float(c[0]), float(c[1])

    points = [(tidy(f["properties"]["DS_NOMBRE"]), *xy(f)) for f in got["mad_topo"] if f["geometry"]]
    points += [(tidy(f["properties"]["nombre"]), *xy(f)) for f in got["cyl_puertos"]]
    points = [p for p in points if usable(p[0]) and x0 <= p[1] <= x1 and y0 <= p[2] <= y1]
    for zid in grids:
        for key, field in (("t5u", "textstring"), ("t5h", "textstring")):
            points += [(n, *xy(f)) for f in got[f"{key}_{zid}"] if usable(n := tidy(f["properties"][field]))]
        points += [(n, *xy(f)) for f in got[f"t10_{zid}"]
                   if f["properties"]["ttggss"] in {"080132", "080171", "080111", "080330", "080348"}
                   and usable(n := tidy(f["properties"]["texto"]), whole_label=False)]

    out: list = []
    resumen = {}
    for zid, (g, st) in grids.items():
        shape = (g.height, g.width)
        tr = from_origin(g.min_x, g.max_y, g.resolution_m, g.resolution_m)
        ha = g.resolution_m ** 2 / 1e4
        layers = {k: np.zeros(shape, np.uint16) for k in ("municipio", "monte", "agua")}

        def burn(geom):
            return rasterize([(geom, 1)], out_shape=shape, transform=tr, dtype=np.uint8).astype(bool)

        def area(layer: str, name: str, mask: np.ndarray, **extra) -> int:
            code = int(layers[layer].max()) + 1
            layers[layer][mask] = code
            out.append({"n": name, "k": layer, "z": zid, "c": code, **extra})
            return code

        muni_names = {0: ""}
        for name, prov, geom in munis:
            m = burn(geom)
            if m.sum() * ha < 5:
                continue
            total = rasterize([(geom, 1)], out_shape=(1200, 1200), dtype=np.uint8,
                              transform=from_origin(*_origin(geom), 50, 50)).sum() * 0.25
            muni_names[area("municipio", name, m, p=prov, part=round(float(min(1.0, m.sum() * ha / total)), 2))] = name
        n_muni = len(out)
        code_grid = np.rint(st["legal_ref"]).astype(int)
        seen = set()
        for code in np.unique(code_grid):
            ref = refs.get(str(code))
            m = re.search(r"— (.*?)(?: y otros)? \(MUP \d+\)", ref["label"]) if ref else None
            if m and usable(m.group(1)):
                area("monte", m.group(1), code_grid == code, m=ref["municipality"])
                seen.add(norm_text(m.group(1)))
        for f in got[f"montes_{zid}"]:
            mask = burn(f["geometry"])
            if mask.sum() * ha < 5:
                continue
            for name in re.split(r",| y ", re.sub(r" y otros$", "", f["properties"]["n_monte"], flags=re.I)):
                name = tidy(name)
                if usable(name) and (norm_text(name), f["properties"]["n_mun"]) not in seen:
                    seen.add((norm_text(name), f["properties"]["n_mun"]))
                    code = int(layers["monte"].max())
                    if not np.array_equal(layers["monte"] == code, mask):
                        area("monte", name, mask, m=f["properties"]["n_mun"])
                    else:
                        out.append({"n": name, "k": "monte", "z": zid, "c": code, "m": f["properties"]["n_mun"]})
        waters: dict = {}
        for f in got[f"agua_{zid}"]:
            name = tidy(f["properties"]["nombre"])
            kind = str(f["properties"]["fenomeno"] or "").capitalize()
            if kind not in {"Embalse", "Laguna", "Lago"} or not usable(name) or "sin nombre" in name.lower():
                continue
            water = burn(f["geometry"])
            if water.any():
                name = re.split(r" [oO] | / ", name)[0]
                name = name if norm_text(name).startswith(("embalse", "lagun", "lago")) else f"{kind} {_de(name)}"
                waters[name] = waters.get(name, False) | water
        for name, water in waters.items():
            area("agua", name, (distance_transform_edt(~water) * g.resolution_m <= WATER_BUFFER_M) & ~water)

        n_area = len(out)
        done: dict = {}
        for name, x, y in points:
            r, c = (int(round(float(v))) for v in g.xy_to_rowcol(x, y))
            if not (0 <= r < g.height and 0 <= c < g.width):
                continue
            key = norm_text(name)
            if any(abs(x - a) + abs(y - b) < 2500 for a, b in done.get(key, ())):
                continue  # el mismo rótulo repetido
            done.setdefault(key, []).append((x, y))
            lon, lat = utm30n_to_wgs84(x, y)
            out.append({"n": name, "k": "paraje", "z": zid, "m": muni_names[int(layers["municipio"][r, c])],
                        "lon": round(float(lon), 5), "lat": round(float(lat), 5)})
        np.savez_compressed(DATA_DIR / "zones" / zid / "places.npz", **layers)
        resumen[zid] = dict(municipios=sum(o["z"] == zid and o["k"] == "municipio" for o in out),
                            montes_y_agua=n_area - n_muni, parajes=len(out) - n_area)

    inside = {(o["n"], o["p"]) for o in out if o["k"] == "municipio"}
    out += [{"n": n, "k": "fuera", "p": p} for n, p, _ in munis if p in PROVINCES and (n, p) not in inside]
    out += [{"n": n, "k": "fuera", "p": p} for n, p in FAMOUS_OUTSIDE]
    out = [o for o in out if core_key(o["n"])]
    head = {"fuentes": "Topónimos y municipios: IDEM Comunidad de Madrid e IDECyL Junta de Castilla y León"}
    body = ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in out)
    PLACES_PATH.write_text(json.dumps(head, ensure_ascii=False)[:-1] + ', "lugares": [\n' + body + "\n]}\n", encoding="utf-8")
    for z, r in resumen.items():
        print(z, r)
    print(len(out), "lugares")


def _de(name: str) -> str:
    return re.sub(r"^de el ", "del ", f"de {name[0].lower() + name[1:] if name[:3] in ('El ', 'La ') else name}")


def _origin(geom) -> tuple:
    xs, ys = [], []

    def walk(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])  # noqa: E702
        else:
            for k in c:
                walk(k)
    walk(geom["coordinates"])
    return min(xs), max(ys)


if __name__ == "__main__":
    main()

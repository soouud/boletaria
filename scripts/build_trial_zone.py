#!/usr/bin/env python3
"""Monta una comarca en prueba (config/trial_zones.yaml) sin tocar las que ya están en la app.

Los guiones build_*.py recorren todas las comarcas y solo conocen fuentes de Madrid y Castilla y León. Este hace lo
mismo para una sola y con fuentes de toda España. Pasos, en orden:
  relieve    Modelo del terreno del IGN y sus derivadas (pendiente, sol, agua).
  geologia   Mapa geológico continuo del IGME (GEODE). Se puede usar también en productos de pago, citándolo.
  bosque     Mapa Forestal de España: árbol y cobertura. El suelo sale de la roca.
  pasto      Pastizales (Foto Fija del Mapa Forestal), para la seta de cardo.
  incendios  EFFIS y Sentinel-2, desde 2025.
  permisos   Montes con ordenanza de setas y normas generales.
  accesos    Minutos a pie desde la carretera (red de transportes del IGN).
  lugares    Municipios, montes y parajes (Nomenclátor del IGN).
  clima      Tiempo diario de 2016 a 2025 (ERA5).
  modelo     Lo «normal» de la comarca para el modelo congelado, sin cambiar lo que aprendió.

Uso:  pip install rasterio requests omfiles && PYTHONPATH=src:scripts python3 scripts/build_trial_zone.py cantalojas_galve relieve bosque ...
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

os.environ["BOLETARIA_TRIAL_ZONES"] = "1"

import numpy as np
import requests

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_zones_config
from boletus_madrid.geo.io import load_raster_stack, save_raster_stack

RAW = DATA_DIR / "raw" / "trial"
IGN_WCS = "https://servicios.idee.es/wcs-inspire/mdt"
IEPNB = "https://iepnb.gob.es/geoserver/ows"


def cached(name: str, url: str, params: dict, binary: bool = False):
    path = RAW / name
    if not path.exists():
        r = requests.get(url, params=params, timeout=280)
        r.raise_for_status()
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    return path if binary else json.loads(path.read_text(encoding="utf-8"))


def iepnb(name: str, layer: str, g, **extra) -> list:
    """Una capa del Ministerio recortada a la comarca. Falla si el servidor no la da entera."""
    d = cached(f"{name}.json", IEPNB, dict(service="WFS", version="2.0.0", request="GetFeature", typeNames=layer, outputFormat="application/json",
                                           srsName="EPSG:25830", **(extra or {"bbox": f"{g.min_x},{g.min_y},{g.max_x},{g.max_y},urn:ogc:def:crs:EPSG::25830"})))
    if d.get("numberMatched") not in (None, "unknown", len(d["features"])):
        raise RuntimeError(f"{name}: descarga incompleta")
    return [f for f in d["features"] if f.get("geometry")]


def burn(g, shapes: list, dtype="float32", fill=0, all_touched=False) -> np.ndarray:
    from rasterio.features import rasterize
    from rasterio.transform import from_origin

    if not shapes:
        return np.full((g.height, g.width), fill, dtype)
    return rasterize(shapes, out_shape=(g.height, g.width), transform=from_origin(g.min_x, g.max_y, g.resolution_m, g.resolution_m),
                     fill=fill, dtype=dtype, all_touched=all_touched)


def relieve(zid: str, cfg) -> None:
    from boletus_madrid.geo.pilot_data import build_pilot_grid, build_zone_static_layers

    g = build_pilot_grid(cfg)
    tif = cached(f"{zid}_mdt.tif", IGN_WCS, dict(
        SERVICE="WCS", VERSION="1.0.0", REQUEST="GetCoverage", COVERAGE="Elevacion25830_5", CRS="EPSG:25830",
        BBOX=f"{g.min_x},{g.min_y},{g.max_x},{g.max_y}", WIDTH=g.width, HEIGHT=g.height, FORMAT="GEOTIFFINT16", INTERPOLATION="bilinear"), binary=True)
    if tif.read_bytes()[:4] not in (b"II*\x00", b"MM\x00*"):
        tif.unlink()
        raise RuntimeError("El IGN no ha devuelto un mapa de alturas")
    grid, layers = build_zone_static_layers(cfg, dem_override_path=tif)
    # Lo que ese guion inventa por altitud (árbol, suelo y permisos) no vale aquí: lo ponen los pasos siguientes
    layers["host_id"][:] = 0
    layers["legal_zone"][:] = 2
    save_raster_stack(DATA_DIR / "zones" / zid, grid, layers)
    shutil.rmtree(DATA_DIR / "zones" / zid / "geotiff")  # solo son para mirar en QGIS y ocupan 3 MB
    d = layers["dem"]
    print(f"{grid.width}x{grid.height} celdas de {grid.resolution_m:.0f} m; altitud de {d.min():.0f} a {d.max():.0f} m, mediana {np.median(d):.0f}")


def _module(name: str):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    return __import__(name)


def bosque(zid: str, cfg) -> None:
    bf = _module("build_forest_layers")
    g, old = load_raster_stack(DATA_DIR / "zones" / zid, forest=False, fires=False)
    box = f"{g.min_x},{g.min_y},{g.max_x},{g.max_y}"
    trees = iepnb(f"{zid}_mfe", bf.MFE_LAYER, g, cql_filter=(
        f"BBOX(geom,{box},'EPSG:25830') AND (id_sp1>0 OR nb_format LIKE '%aral%' OR nb_format2 LIKE '%aral%')"))
    host = burn(g, [(f["geometry"], bf.host_and_species(f["properties"])[0]) for f in trees])
    species = burn(g, [(f["geometry"], bf.host_and_species(f["properties"])[1]) for f in trees])
    cover = burn(g, [(f["geometry"], bf.canopy(f["properties"])) for f in trees])
    ph, sand = suelo(zid, g, trees)
    np.savez_compressed(DATA_DIR / "zones" / zid / "forest.npz", forest_official=np.ones(host.shape, np.uint8), host_id=host.astype(np.uint8),
                        tree_species=species.astype(np.int16), fcc_pct=cover.astype(np.int16),
                        soil_ph_x100=np.where(np.isfinite(ph), np.round(np.nan_to_num(ph) * 100), -1).astype(np.int16),
                        soil_sand_pct=np.where(np.isfinite(sand), np.nan_to_num(sand), -1).astype(np.int16))
    ha = g.resolution_m**2 / 1e4
    names = {1: "pinar", 2: "melojar", 3: "castaño", 4: "haya", 5: "encina", 6: "jaral"}
    print({names[k]: round(float((host == k).sum() * ha)) for k in names if (host == k).any()}, "ha;",
          f"suelo con dato en el {100 * np.isfinite(ph).mean():.0f} %")


IGME = "https://mapas.igme.es/gis/services/Cartografia_Geologica/IGME_Geode_50/MapServer/WMSServer"
IGME_LAYER = "1"  # «Recintos geología»


def _igme(params: dict, good) -> bytes:
    """El servicio del IGME falla a ratos: se insiste."""
    for _ in range(10):
        try:
            r = requests.get(IGME, timeout=40, params=dict(service="WMS", version="1.1.1", srs="EPSG:25830", styles="", **params))
            if good(r.content):
                return r.content
        except requests.RequestException:
            pass
        time.sleep(2)
    raise RuntimeError("El IGME no responde")


def geologia(zid: str, cfg) -> None:
    """Roca de cada mancha del mapa geológico. El IGME solo lo da como imagen: se separan los colores y se pregunta por cada mancha."""
    import io

    from PIL import Image
    from scipy.ndimage import binary_opening, distance_transform_edt, find_objects, label

    g, _ = load_raster_stack(DATA_DIR / "zones" / zid, forest=False, fires=False)
    k = 4  # píxeles de imagen por celda
    box = f"{g.min_x},{g.min_y},{g.max_x},{g.max_y}"
    png = _igme(dict(request="GetMap", bbox=box, width=g.width * k, height=g.height * k, layers=IGME_LAYER, format="image/png"),
                lambda b: b[:4] == b"\x89PNG")
    im = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.int64)
    colour = im[..., 0] * 65536 + im[..., 1] * 256 + im[..., 2]
    values, counts = np.unique(colour, return_counts=True)
    # Contactos y tramas rayadas son líneas finas encima del color: se borran y se rellenan con el color de al lado
    solid = [v for v in values[counts >= 100] if v != 0 and binary_opening(colour == v, np.ones((3, 3), bool)).sum() >= 48]
    known = np.isin(colour, solid)
    colour = colour[tuple(distance_transform_edt(~known, return_distances=False, return_indices=True))]
    patches, n = np.zeros(colour.shape, np.int32), 0
    for v in solid:
        part, m = label(colour == v)
        patches[part > 0] = part[part > 0] + n
        n += m
    size = np.bincount(patches.ravel(), minlength=n + 1)
    # Menos de 0,75 ha son rayas del dibujo (contactos): toman la roca de al lado
    keep = [i for i in range(1, n + 1) if size[i] >= 48]
    boxes = find_objects(patches)
    step = g.resolution_m / k

    def ask(i: int) -> tuple:
        sl = boxes[i - 1]
        d = distance_transform_edt(np.pad(patches[sl] == i, 1))
        r, c = np.unravel_index(int(d.argmax()), d.shape)
        x = g.min_x + (sl[1].start + c - 0.5) * step
        y = g.max_y - (sl[0].start + r - 0.5) * step
        raw = _igme(dict(request="GetFeatureInfo", bbox=f"{x - 50},{y - 50},{x + 50},{y + 50}", width=101, height=101, x=50, y=50,
                         layers=IGME_LAYER, query_layers=IGME_LAYER, info_format="application/geo+json"), lambda b: b'"features"' in b)
        found = json.loads(raw)["features"]
        return i, str(found[0]["properties"].get("Descripción Unidad Geológica") or "").strip() if found else ""

    with ThreadPoolExecutor(6) as ex:
        rock = {i: t for i, t in ex.map(ask, keep) if t}
    names = sorted(set(rock.values()))
    code = np.zeros(n + 1, np.int32)
    for i, t in rock.items():
        code[i] = names.index(t) + 1
    big = code[patches]
    near = distance_transform_edt(big == 0, return_distances=False, return_indices=True)
    out = big[tuple(near)][k // 2 :: k, k // 2 :: k]
    RAW.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(RAW / f"{zid}_geologia.npz", unit=out.astype(np.int16), names=np.array(names))
    print(f"{len(keep)} manchas, {len(names)} rocas distintas; con roca conocida antes de rellenar, {100 * (big > 0).mean():.0f} %")


def suelo(zid: str, g, trees: list) -> tuple:
    """(pH, arena) según la roca, con el mismo criterio que en Castilla y León. Falla si falta el paso `geologia`."""
    from boletus_madrid.geo.vector_ingest import map_idecyl_lithology

    d = np.load(RAW / f"{zid}_geologia.npz")
    pair = [map_idecyl_lithology(t) for t in d["names"]]
    return tuple(np.array([np.nan] + [p[k] for p in pair], np.float32)[d["unit"]] for k in (0, 1))


def _only_this_zone(module, zid: str, cfg) -> None:
    """Los demás guiones recorren todas las comarcas y escriben un resumen: aquí, solo esta y sin tocar ese resumen."""
    module.load_zones_config = lambda *a, **k: {zid: cfg}


def _keep(path: Path):
    """Copia de seguridad de un resumen que el guion va a reescribir."""
    return path, path.read_bytes() if path.exists() else None


def _restore(kept: tuple, save_as: Path) -> None:
    path, before = kept
    if path.exists():
        shutil.copy(path, save_as)
    if before is not None:
        path.write_bytes(before)


def pasto(zid: str, cfg) -> None:
    m = _module("build_landcover_layers")
    _only_this_zone(m, zid, cfg)
    kept = _keep(DATA_DIR / "validation" / "landcover_layers.json")
    sys.argv = ["x"]
    m.SANITY_ZERO_POINTS = []
    m.main()
    _restore(kept, RAW / f"{zid}_landcover.json")


def incendios(zid: str, cfg) -> None:
    m = _module("build_fire_layers")
    _only_this_zone(m, zid, cfg)
    m.TILES[zid] = "30/T/VL"
    kept = _keep(DATA_DIR / "validation" / "fire_layers.json")
    m.main()
    _restore(kept, RAW / f"{zid}_fire.json")


def clima(zid: str, cfg) -> None:
    m = _module("build_climate_archive")
    _only_this_zone(m, zid, cfg)
    m.main()


def permisos(zid: str, cfg) -> None:
    import yaml

    from boletus_madrid.geo import legal_official as lo

    g, st = load_raster_stack(DATA_DIR / "zones" / zid, official_legal=False, fires=False)
    rules = yaml.safe_load((CONFIG_DIR / "trial_legal.yaml").read_text(encoding="utf-8"))[zid]
    towns = iepnb(f"{zid}_municipios", "cartografia_base:ttmm", g)
    montes = iepnb(f"{zid}_montes", "propiedad_montes:propiedad_montes_2025", g)
    inside = burn(g, [(f["geometry"], 1) for f in towns if f["properties"]["pro_ine"] in PROVINCE_INE[rules["province"]]], "uint8") > 0
    by_id: dict = {}
    for f in montes:
        by_id.setdefault(f["properties"]["monte_ca"], []).append(f["geometry"])
    public = burn(g, [(f["geometry"], 1) for f in montes if "Públicos" in str(f["properties"]["nombre_propiedad"])], "uint8") > 0
    wood = st["host_id"] > 0.5
    general = rules["general"]
    zone = np.where(wood & ~inside, 1, 2)
    ref = np.where(wood & ~inside, lo.REF_UNLISTED, np.where(public, general["public"]["ref"], general["private"]["ref"]))
    ref[~inside & ~wood] = 0
    refs = {}
    for kind, name in (("public", "monte público"), ("private", "terreno particular o sin catalogar")):
        refs[general[kind]["ref"]] = {
            "label": f"Libre hasta 5 kg al día salvo cartel — {name}", "municipality": "Norma de Castilla-La Mancha",
            "permit_url": general["url"], "permit_label": "Ver la norma (Orden de 15-11-2016)", "permit_note": general[kind]["note"],
            "permit_tokens": []}
    ha = g.resolution_m**2 / 1e4
    for p in rules["permits"]:
        missing = [m for m in p["montes"] if m not in by_id]
        if missing:
            raise RuntimeError(f"{p['owner']}: el Ministerio no da los montes {missing}")
        mask = burn(g, [(x, 1) for m in p["montes"] for x in by_id[m]], "uint8") > 0
        zone[mask], ref[mask] = 1, p["ref"]
        numbers = ", ".join(m.removeprefix("GU") for m in p["montes"])
        refs[p["ref"]] = {
            "label": f"Regulado — montes de {p['owner']} (MUP {numbers}). Permiso requerido", "municipality": p["owner"],
            "permit_url": p["url"], "permit_label": f"Ver la ordenanza — {p['owner']}", "permit_note": p["note"],
            "permit_tokens": [p["owner"].lower()]}
        print(f"  {p['owner']:20s} {mask.sum() * ha:6.0f} ha, {(mask & wood).sum() * ha:6.0f} de bosque")
    np.savez_compressed(DATA_DIR / "zones" / zid / "legal.npz", legal_zone=zone.astype(np.int16), legal_ref=ref.astype(np.int16),
                        legal_autumn=np.zeros(zone.shape, np.int16))
    path = CONFIG_DIR / "trial_legal_refs.json"
    path.write_text(json.dumps({"fuentes": "Ministerio (propiedad de los montes, 2025), ordenanzas municipales y Orden de 15-11-2016",
                                "refs": {str(k): refs[k] for k in sorted(refs)}}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print({n: f"{100 * float((wood & m).sum() / wood.sum()):.0f} % del bosque" for n, m in (
        ("con permiso", (zone == 1) & (ref != lo.REF_UNLISTED)), ("otro monte público", ref == general["public"]["ref"]),
        ("particular", ref == general["private"]["ref"]), ("sin aclarar", ref == lo.REF_UNLISTED))})


PROVINCE_INE = {"Guadalajara": ("19", 19)}
IGN_ROADS = "https://servicios.idee.es/wfs-inspire/transportes"
IGN_NAMES = "https://www.ign.es/wfs-inspire/ngbe"


def _ign(url: str, params: dict) -> str:
    """Servicios INSPIRE del IGN: solo dan GML."""
    for _ in range(4):
        try:
            r = requests.get(url, params=dict(service="WFS", version="2.0.0", request="GetFeature", **params), timeout=100)
            if r.ok and "ExceptionReport" not in r.text[:600]:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3)
    raise RuntimeError(f"No responde {url}")


def _tiles(g, size: float = 3000.0) -> list:
    xs, ys = np.arange(g.min_x, g.max_x, size), np.arange(g.min_y, g.max_y, size)
    return [f"{x},{y},{min(x + size, g.max_x)},{min(y + size, g.max_y)},urn:ogc:def:crs:EPSG::25830" for x in xs for y in ys]


def _roads(zid: str, g) -> dict:
    path = RAW / f"{zid}_viales.json"
    if not path.exists():
        with ThreadPoolExecutor(3) as ex:
            pages = list(ex.map(lambda b: _ign(IGN_ROADS, dict(typeNames="tn-ro:RoadLink", srsName="urn:ogc:def:crs:EPSG::25830", bbox=b, count=5000)), _tiles(g)))
        lines = {}
        for page in pages:
            for m in re.findall(r"<tn-ro:RoadLink .*?</tn-ro:RoadLink>", page, re.S):
                key = re.search(r'gml:id="TN-RO_ROADLINK_VIAL_TR(\w+)"', m).group(1)
                lines[key] = [np.array(p.split(), float).reshape(-1, 2).tolist() for p in re.findall(r"<gml:posList[^>]*>([^<]+)", m)]
        ids = sorted(lines)
        form: dict = {}

        def ask(chunk: list) -> dict:
            text = _ign(IGN_ROADS, dict(resourceId=",".join(f"TN-RO_FORMOFWAY_TIPO_VI{i}" for i in chunk)))
            return {re.search(r'gml:id="TN-RO_FORMOFWAY_TIPO_VI(\w+)"', m).group(1): re.search(r"FormOfWayValue/(\w+)", m).group(1)
                    for m in re.findall(r"<tn-ro:FormOfWay .*?</tn-ro:FormOfWay>", text, re.S) if "FormOfWayValue/" in m}

        with ThreadPoolExecutor(4) as ex:
            for part in ex.map(ask, [ids[i : i + 40] for i in range(0, len(ids), 40)]):
                form.update(part)
        path.write_text(json.dumps({"lines": lines, "form": form}), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def accesos(zid: str, cfg) -> None:
    """Coche: carreteras y calles. Lo que el IGN marca como pista, o deja sin tipo, cuenta solo a pie: es lo prudente."""
    m = _module("build_access_layers")
    g, st = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
    d = _roads(zid, g)
    kinds: dict = {"coche": [], "pie": []}
    for key, parts in d["lines"].items():
        by_car = d["form"].get(key) in ("singleCarriageway", "dualCarriageway", "motorway", "roundabout", "slipRoad")
        kinds["coche" if by_car else "pie"] += [({"type": "LineString", "coordinates": p}, 1) for p in parts]
    car, path = (burn(g, kinds[k], "uint8", all_touched=True) > 0 for k in ("coche", "pie"))
    minutes = m.walking_minutes(st["dem"].astype(float), g.resolution_m, car, path, np.zeros(car.shape, bool))
    np.savez_compressed(DATA_DIR / "zones" / zid / "access.npz",
                        walk_min=np.where(np.isfinite(minutes), np.minimum(np.rint(minutes), m.MAX_MIN), 255).astype(np.uint8))
    v = np.where(np.isfinite(minutes), minutes, m.MAX_MIN)[st["host_id"] > 0.5]
    print(f"{len(kinds['coche'])} tramos con coche y {len(kinds['pie'])} a pie; al bosque, mediana {np.median(v):.0f} min; "
          f"a menos de 15 min, {100 * (v < 15).mean():.0f} %; a más de una hora, {100 * (v > 60).mean():.0f} %")


def lugares(zid: str, cfg) -> None:
    """Municipios y montes como superficie; parajes, montañas y arroyos como punto (config/trial_places.json)."""
    from boletus_madrid.geo.crs import utm30n_to_wgs84
    from boletus_madrid.recolector.places import core_key, norm_text

    bp = _module("build_places")
    g, _ = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
    ha = g.resolution_m**2 / 1e4
    layers = {k: np.zeros((g.height, g.width), np.uint16) for k in ("municipio", "monte", "agua")}
    out, names = [], {0: ""}
    for f in iepnb(f"{zid}_municipios", "cartografia_base:ttmm", g):
        mask = burn(g, [(f["geometry"], 1)], "uint8") > 0
        if mask.sum() * ha < 5:
            continue
        code = len(names)
        names[code] = f["properties"]["nombre"]
        layers["municipio"][mask] = code
        total = f["properties"]["area_ha"]
        prov = "Guadalajara" if f["properties"]["pro_ine"] in PROVINCE_INE["Guadalajara"] else "Segovia"
        out.append({"n": names[code], "k": "municipio", "z": zid, "c": code, "p": prov, "part": round(float(min(1.0, mask.sum() * ha / total)), 2)})
    page = _ign(IGN_NAMES, dict(typeNames="gn:NamedPlace", srsName="urn:ogc:def:crs:EPSG::25830", count=20000,
                                bbox=f"{g.min_x},{g.min_y},{g.max_x},{g.max_y},urn:ogc:def:crs:EPSG::25830"))
    kinds = {"Paraje", "Montaña", "Alineación montañosa", "Depresión", "Llanura", "Paso de montaña", "Vertientes", "Entidad singular", "Núcleos de población", "Capital de EATIM"}
    done: dict = {}
    seen_kinds: dict = {}
    for m in re.findall(r"<gn:NamedPlace .*?</gn:NamedPlace>", page, re.S):
        kind = re.search(r"LocalisedCharacterString[^>]*>([^<]+)", m).group(1).strip()
        seen_kinds[kind] = seen_kinds.get(kind, 0) + 1
        name = bp.tidy(re.search(r"<gn:text>([^<]+)", m).group(1))
        pos = re.search(r"<gml:pos(?:List)?[^>]*>([^<]+)", m)
        if kind not in kinds or not pos or not bp.usable(name) or name in names.values():
            continue
        x, y = map(float, pos.group(1).split()[:2])
        r, c = (int(round(float(v))) for v in g.xy_to_rowcol(x, y))
        key = norm_text(name)
        if not (0 <= r < g.height and 0 <= c < g.width) or any(abs(x - a) + abs(y - b) < 2500 for a, b in done.get(key, ())):
            continue
        done.setdefault(key, []).append((x, y))
        lon, lat = utm30n_to_wgs84(x, y)
        out.append({"n": name, "k": "paraje", "z": zid, "m": names[int(layers["municipio"][r, c])], "lon": round(float(lon), 5), "lat": round(float(lat), 5)})
    np.savez_compressed(DATA_DIR / "zones" / zid / "places.npz", **layers)
    out = [o for o in out if core_key(o["n"])]
    body = ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in out)
    (CONFIG_DIR / "trial_places.json").write_text(
        '{"fuentes": "Nomenclátor Geográfico Básico de España y límites municipales (IGN)", "lugares": [\n' + body + "\n]}\n", encoding="utf-8")
    print(len(names) - 1, "municipios y", sum(o["k"] == "paraje" for o in out), "parajes;", seen_kinds)


def zone_normals(zid: str, cfg) -> dict:
    """Los mismos cálculos por comarca que scripts/freeze_shadow_model.py, con los pesos ya congelados."""
    from boletus_madrid.model import shadow as sh

    fz = _module("freeze_shadow_model")
    m = sh.load_model()
    raw = np.load(RAW / "aemet_diario.npz")  # observaciones diarias de AEMET 2009-2025: id, prec, tmed, tmin
    days = [(fz.FIRST + timedelta(days=i)).isoformat() for i in range((fz.LAST - fz.FIRST).days + 1)]
    doy, year = sh.day_of_year(days), np.array([int(x[:4]) for x in days])
    _, st = load_raster_stack(DATA_DIR / "zones" / zid, fires=False)
    height = float(np.median(st["dem"][st["fcc_pct"] >= 30]))
    w = fz.zone_history(cfg, {k: raw[k] for k in ("id", "prec", "tmed", "tmin")})
    w[1:] += sh.LAPSE_C_PER_M * (height - float(cfg.ref_station["elev_m"]))
    signals = sh.compute_signals(*w)
    normal = sh.normals(signals, doy)
    idx = np.flatnonzero(year >= fz.YEARS[0])
    past = np.full((len(sh.SPECIES), len(fz.YEARS), 53), np.nan)
    for s in range(len(sh.SPECIES)):
        v = sh.raw_score(m, sh.build_features(signals, normal, m["calendar"][s], idx, doy))
        for y in fz.YEARS:
            for k in range(53):
                q = (year[idx] == y) & ((doy[idx] - 1) // 7 == k)
                if q.any():
                    past[s, y - fz.YEARS[0], k] = v[q].mean()
    print(f"altitud del bosque {height:.0f} m, lluvia media {w[0].mean() * 365:.0f} mm/año")
    return {**{f"normal_{k}": v[None].astype(np.float32) for k, v in normal.items()}, "zones": np.array([zid]), "zone_elev_m": np.array([height]),
            "past_scores": past[None].astype(np.float32), "stations": np.array([",".join(x["idema"] for x in cfg.stations)])}


def modelo(zid: str, cfg) -> None:
    from boletus_madrid.model import shadow as sh

    # Antes, la misma cuenta con una comarca conocida: tiene que dar lo que ya está congelado
    # (no vale cualquiera: en Rincón y Urbión se corrigió después la altitud de una estación y salen centésimas distintas)
    known = "avila_gredos"
    m, again = sh.load_model(), zone_normals(known, load_zones_config()[known])
    z = int(np.flatnonzero(m["zones"] == known)[0])
    worst = max(float(np.nanmax(np.abs(again[k][0] - m[k][z]))) for k in again if again[k].dtype.kind == "f")
    if worst > 1e-3:
        raise RuntimeError(f"La cuenta no reproduce lo congelado en {known}: difiere en {worst}")
    np.savez_compressed(sh.TRIAL_ZONES_PATH, **zone_normals(zid, cfg))
    print(f"comprobado con {known} (diferencia máxima {worst:.1e})")


STEPS = {"relieve": relieve, "geologia": geologia, "bosque": bosque, "pasto": pasto, "incendios": incendios,
         "permisos": permisos, "accesos": accesos, "lugares": lugares, "clima": clima, "modelo": modelo}


def main() -> None:
    zid, steps = sys.argv[1], sys.argv[2:]
    cfg = load_zones_config()[zid]
    for s in steps:
        print(f"== {s}")
        STEPS[s](zid, cfg)


if __name__ == "__main__":
    main()

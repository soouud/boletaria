#!/usr/bin/env python3
"""Monta una comarca nueva sin tocar las que ya están en la app.

Sirve para las que llevan `national_maps: true` en config/madrid_zones.yaml. Los guiones build_{forest,legal,access,places}*.py
solo conocen fuentes de Madrid y Castilla y León; este hace lo mismo para una sola comarca y con fuentes de toda España. Pasos, en orden:
  relieve    Modelo del terreno del IGN y sus derivadas (pendiente, sol, agua).
  geologia   Mapa geológico continuo del IGME (GEODE). Se puede usar también en productos de pago, citándolo.
  bosque     Mapa Forestal de España: árbol y cobertura. El suelo sale de la roca.
  pasto      Pastizales (Foto Fija del Mapa Forestal), para la seta de cardo.
  incendios  EFFIS y Sentinel-2, desde 2025.
  permisos   Montes con permiso y norma general, según config/permit_rules.yaml.
  accesos    Minutos a pie desde la carretera (red de transportes del IGN).
  lugares    Municipios, montes y parajes (Nomenclátor del IGN).
  clima      Tiempo diario de 2016 a 2025 (ERA5).
  altitud    Cuántos metros «más arriba» está la comarca según su clima. Hay que copiarlo en la configuración.
  modelo     Lo «normal» de la comarca para el modelo congelado, sin cambiar lo que aprendió.

Uso:  pip install rasterio requests omfiles && PYTHONPATH=src:scripts python3 scripts/build_zone.py burgos_pinares relieve geologia bosque ...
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

import numpy as np
import requests

from boletus_madrid.config import CONFIG_DIR, DATA_DIR, load_zones_config
from boletus_madrid.geo.io import load_raster_stack, save_raster_stack

RAW = DATA_DIR / "raw" / "added"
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


def _mdt(name: str, box: tuple, width: int, height: int, how: str) -> np.ndarray:
    """Un trozo del modelo del terreno de 5 m del IGN, muestreado a `width` x `height`."""
    import tifffile

    tif = cached(f"{name}.tif", IGN_WCS, dict(
        SERVICE="WCS", VERSION="1.0.0", REQUEST="GetCoverage", COVERAGE="Elevacion25830_5", CRS="EPSG:25830",
        BBOX=",".join(map(str, box)), WIDTH=width, HEIGHT=height, FORMAT="GEOTIFFINT16", INTERPOLATION=how), binary=True)
    if tif.read_bytes()[:4] not in (b"II*\x00", b"MM\x00*"):
        tif.unlink()
        raise RuntimeError("El IGN no ha devuelto un mapa de alturas")
    return tifffile.imread(str(tif))


def _mdt_5m(zid: str, g) -> np.ndarray:
    """La comarca entera a 5 m, en trozos de 10 km como mucho."""
    k = int(round(g.resolution_m / 5.0))
    n = 2000 // k
    out = np.empty((g.height * k, g.width * k), np.int16)
    for r in range(0, g.height, n):
        for c in range(0, g.width, n):
            h, w = min(n, g.height - r), min(n, g.width - c)
            box = (g.min_x + c * g.resolution_m, g.max_y - (r + h) * g.resolution_m, g.min_x + (c + w) * g.resolution_m, g.max_y - r * g.resolution_m)
            out[r * k : (r + h) * k, c * k : (c + w) * k] = _mdt(f"{zid}_mdt5_{r}_{c}", box, w * k, h * k, "nearest")
    return out


# Riscos mirados uno a uno en el modelo de 5 m: laderas que bajan de verdad hasta el río, no rebotes del láser (fila, columna)
CHECKED_CLIFFS = {
    "navarra_erro": {(275, 460), (407, 323), (408, 330), (414, 333)},
    # Cañones del Najerilla y del Iregua, cortados de Viguera y Torrecilla y el circo de Cebollera
    "rioja_cameros": {
        (0, 130), (0, 285), (0, 286), (0, 287), (3, 281), (4, 280), (6, 124), (10, 114), (13, 139), (14, 141), (17, 146), (22, 90), (26,
        81), (49, 224), (50, 224), (51, 66), (55, 77), (58, 90), (90, 17), (94, 26), (94, 38), (95, 38), (97, 39), (101, 36), (103, 38),
        (103, 75), (105, 38), (107, 1), (109, 8), (111, 7), (112, 7), (114, 78), (115, 74), (117, 20), (118, 20), (142, 109), (146, 103),
        (147, 103), (196, 0), (202, 0), (300, 138), (319, 0), (320, 8), (344, 0), (393, 42)},
}


def relieve(zid: str, cfg) -> None:
    import tifffile

    from boletus_madrid.geo.pilot_data import build_pilot_grid, build_zone_static_layers
    from boletus_madrid.geo.terrain import cliff_cells, repair_dem

    g = build_pilot_grid(cfg)
    dem = _mdt(f"{zid}_mdt", (g.min_x, g.min_y, g.max_x, g.max_y), g.width, g.height, "bilinear")
    # El modelo del IGN trae rebotes del láser que no son suelo: en Cantalojas, picos de hasta 378 m
    dem, wrong = repair_dem(dem, _mdt_5m(zid, g))
    cliffs = cliff_cells(dem)
    for cell in CHECKED_CLIFFS.get(zid, ()):
        cliffs[cell] = False
    print(f"{int(wrong.sum())} celdas con picos falsos, corregidas; {int(cliffs.sum())} a más de 60 m de sus vecinas (riscos), sin contar {len(CHECKED_CLIFFS.get(zid, ()))} ya mirados")
    if cliffs.sum() > 3:
        raise RuntimeError(f"El relieve sigue roto: {np.argwhere(cliffs)[:10].tolist()} (fila, columna). Míralo antes de seguir")
    tif = RAW / f"{zid}_mdt_limpio.tif"
    tifffile.imwrite(str(tif), dem)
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
    from boletus_madrid.geo.vector_ingest import soil_under_trees

    bf = _module("build_forest_layers")
    g, old = load_raster_stack(DATA_DIR / "zones" / zid, forest=False, fires=False)
    box = f"{g.min_x},{g.min_y},{g.max_x},{g.max_y}"
    trees = iepnb(f"{zid}_mfe", bf.MFE_LAYER, g, cql_filter=(
        f"BBOX(geom,{box},'EPSG:25830') AND (id_sp1>0 OR nb_format LIKE '%aral%' OR nb_format2 LIKE '%aral%')"))
    host = burn(g, [(f["geometry"], bf.host_and_species(f["properties"])[0]) for f in trees])
    species = burn(g, [(f["geometry"], bf.host_and_species(f["properties"])[1]) for f in trees])
    cover = burn(g, [(f["geometry"], bf.canopy(f["properties"])) for f in trees])
    ph, sand, shore = soil_under_trees(host, *suelo(zid, g, trees))
    np.savez_compressed(DATA_DIR / "zones" / zid / "forest.npz", forest_official=np.ones(host.shape, np.uint8), host_id=host.astype(np.uint8),
                        tree_species=species.astype(np.int16), fcc_pct=cover.astype(np.int16),
                        soil_ph_x100=np.where(np.isfinite(ph), np.round(np.nan_to_num(ph) * 100), -1).astype(np.int16),
                        soil_sand_pct=np.where(np.isfinite(sand), np.nan_to_num(sand), -1).astype(np.int16))
    ha = g.resolution_m**2 / 1e4
    names = {1: "pinar", 2: "melojar", 3: "castaño", 4: "haya", 5: "encina", 6: "jaral"}
    print({names[k]: round(float((host == k).sum() * ha)) for k in names if (host == k).any()}, "ha;",
          f"suelo con dato en el {100 * np.isfinite(ph).mean():.0f} %; {int(shore.sum())} celdas de orilla con el suelo de al lado")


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
    kept = _keep(DATA_DIR / "validation" / "fire_layers.json")
    m.main()
    _restore(kept, RAW / f"{zid}_fire.json")


def clima(zid: str, cfg) -> None:
    m = _module("build_climate_archive")
    _only_this_zone(m, zid, cfg)
    m.main()


def _monte_number(p: dict):
    """Número del catálogo de utilidad pública. En Guadalajara está en `monte_ca` («GU15»); en las demás, en `cmup`."""
    m = re.fullmatch(r"GU(\d+)", str(p["monte_ca"]))
    return int(m.group(1)) if m else p["cmup"]


def _cotos() -> dict:
    """Cotos de la Junta de Castilla y León por clave. Ojo: no trae los que gestiona Micocyl."""
    d = cached("cyl_cotos.json", "https://idecyl.jcyl.es/geoserver/wfs", dict(
        service="WFS", version="2.0.0", request="GetFeature", typeNames="micologia:mico_cyl_zonas_reguladas_peri", outputFormat="application/json", srsName="EPSG:25830"))
    return {f["properties"]["c_clave_id"]: f["geometry"] for f in d["features"] if f.get("geometry")}


def _acotados_navarra() -> dict:
    """Los 16 acotados de setas de Navarra por nombre (IDENA, CC BY 4.0, contenido de enero de 2020)."""
    d = cached("navarra_acotados.json", "https://idena.navarra.es/ogc/wfs", dict(
        service="WFS", version="2.0.0", request="GetFeature", typeNames="IDENA:FOREST_Pol_AMicologico", outputFormat="application/json", srsName="EPSG:25830"))
    return {f["properties"]["TEMATICO"].strip(): f["geometry"] for f in d["features"] if f.get("geometry")}


def permisos(zid: str, cfg) -> None:
    import yaml

    from boletus_madrid.geo import legal_official as lo
    from boletus_madrid.recolector.places import norm_text

    g, st = load_raster_stack(DATA_DIR / "zones" / zid, official_legal=False, fires=False)
    every = yaml.safe_load((CONFIG_DIR / "permit_rules.yaml").read_text(encoding="utf-8"))
    rules = every[zid]
    general = rules["general"]
    towns = iepnb(f"{zid}_municipios", "cartografia_base:ttmm", g)
    montes = iepnb(f"{zid}_montes", "propiedad_montes:propiedad_montes_2025", g)
    inside = burn(g, [(f["geometry"], 1) for f in towns if int(f["properties"]["pro_ine"]) in general["provinces"]], "uint8") > 0
    by_number: dict = {}
    names = [PROVINCES[c] for c in general["provinces"]]
    for f in montes:
        if not any(n in f["properties"]["list_nombres_nuts3"] for n in names):
            continue  # cada provincia numera los suyos desde el 1
        by_number.setdefault(_monte_number(f["properties"]), []).append(f["geometry"])
    public = burn(g, [(f["geometry"], 1) for f in montes if "Públicos" in str(f["properties"]["nombre_propiedad"])], "uint8") > 0
    needs_cotos = any(p.get("cotos") for p in [*rules["permits"], rules.get("unconfirmed") or {}])
    cotos = _cotos() if needs_cotos else {}
    if any(p.get("acotados") for p in rules["permits"]):
        cotos = {**cotos, **_acotados_navarra()}

    def area(p: dict) -> np.ndarray:
        named = [*(p.get("cotos") or ()), *(p.get("acotados") or ())]
        missing = [m for m in p.get("montes") or () if m not in by_number] + [c for c in named if c not in cotos]
        if missing:
            raise RuntimeError(f"No encuentro estos montes o cotos: {missing}")
        shapes = [x for m in p.get("montes") or () for x in by_number[m]] + [cotos[c] for c in named]
        return burn(g, [(x, 1) for x in shapes], "uint8") > 0

    wood = st["host_id"] > 0.5
    zone = np.where(wood & ~inside, 1, 2)
    ref = np.where(wood & ~inside, lo.REF_UNLISTED, np.where(public, general["public"]["ref"], general["private"]["ref"]))
    ref[~inside & ~wood] = 0
    if general.get("unknown"):
        zone[inside] = 1
    unconf_ref = (rules.get("unconfirmed") or {}).get("ref") or lo.REF_UNLISTED
    if rules.get("unconfirmed"):
        mask = area(rules["unconfirmed"])
        zone[mask], ref[mask] = 1, unconf_ref
    refs = {}
    closed_meta = {
        k: general[k]
        for k in ("closed_weekdays", "region", "closed_source")
        if general.get(k) is not None
    }
    if unconf_ref != lo.REF_UNLISTED:
        refs[unconf_ref] = {
            "label": "Sin confirmar — pregunta en el ayuntamiento",
            "municipality": general["name"],
            "permit_url": general["source"],
            "permit_label": "Ver la norma",
            "permit_note": "No está confirmado si este monte exige permiso de coto: pregunta en el ayuntamiento antes de ir. " + general["public"]["note"],
            "permit_tokens": [],
            "no_contour": True,
            **closed_meta,
        }
    for kind, name in (("public", "monte público"), ("private", "terreno particular o sin catalogar")):
        refs[general[kind]["ref"]] = {
            "label": f"{general['label']} — {name}", "municipality": general["name"], "permit_url": general["source"],
            "permit_label": "Ver la norma", "permit_note": general[kind]["note"], "permit_tokens": [],
            **closed_meta,
            **({"no_contour": True} if general.get("unknown") else {})}
    ha = g.resolution_m**2 / 1e4
    for p in rules["permits"]:
        mask = area(p) & ~inside if p.get("outside") else area(p)
        zone[mask], ref[mask] = 1, p["ref"]
        code = p.get("code") or ", ".join(p.get("cotos") or ()) or ("acotado oficial" if p.get("acotados") else "MUP " + ", ".join(map(str, p["montes"])))
        # Cómo puede venir escrito en el permiso, ya sin tildes ni signos: el nombre y la clave
        keys = [k for a, n in re.findall(r"([A-Z]+)-(\d{5})", code) for k in (f"{a} {n}".lower(), f"{a} {n[:2]} {n[2:]}".lower())]
        p_closed = {
            **closed_meta,
            **{k: p[k] for k in ("closed_weekdays", "region", "closed_source") if p.get(k) is not None},
        }
        refs[p["ref"]] = {
            "label": f"Regulado — {p['owner']} ({code}). Permiso requerido", "municipality": p["owner"],
            "permit_url": p.get("online") or p["source"],
            **({"permit_day_url": p["online_day"]} if p.get("online_day") else {}),
            "permit_label": f"Sacar el permiso — {p['owner']}" if p.get("online") else f"Ver la fuente oficial — {p['owner']}",
            "permit_note": " ".join([p["price"], p["limit"], p["caveat"], *([f"Teléfono: {p['phone']}."] if p.get("phone") else [])]),
            "permit_tokens": [norm_text(p["owner"]), *map(norm_text, p.get("tokens") or ()), *keys],
            **p_closed}
        print(f"  {p['owner']:32s} {mask.sum() * ha:6.0f} ha, {(mask & wood).sum() * ha:6.0f} de bosque")
    np.savez_compressed(DATA_DIR / "zones" / zid / "legal.npz", legal_zone=zone.astype(np.int16), legal_ref=ref.astype(np.int16),
                        legal_autumn=np.zeros(zone.shape, np.int16))
    if cfg.hidden:
        refs = {k: {**v, "hidden_zone": zid} for k, v in refs.items()}
    path = CONFIG_DIR / "legal_refs_added.json"
    known = json.loads(path.read_text(encoding="utf-8"))["refs"] if path.exists() else {}
    others = {
        str(x["ref"])
        for z, r in every.items()
        if z != zid
        for x in (
            *r["permits"],
            r["general"]["public"],
            r["general"]["private"],
            *([r["unconfirmed"]] if isinstance(r.get("unconfirmed"), dict) and r["unconfirmed"].get("ref") else []),
        )
    }
    known = {**{k: v for k, v in known.items() if k in others}, **{str(k): v for k, v in refs.items()}}
    path.write_text(json.dumps({"fuentes": "config/permit_rules.yaml", "refs": {k: known[k] for k in sorted(known, key=int)}},
                               indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print({n: f"{100 * float((wood & m).sum() / wood.sum()):.0f} % del bosque" for n, m in (
        ("con permiso", np.isin(ref, [p["ref"] for p in rules["permits"]])), ("otro monte público", ref == general["public"]["ref"]),
        ("particular", ref == general["private"]["ref"]), ("sin aclarar", ref == lo.REF_UNLISTED))})


IGN_ROADS = "https://servicios.idee.es/wfs-inspire/transportes"
PROVINCES = {9: "Burgos", 16: "Cuenca", 19: "Guadalajara", 20: "Gipuzkoa", 26: "La Rioja", 31: "Navarra", 40: "Segovia", 42: "Soria", 44: "Teruel"}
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
    """Municipios y montes como superficie; parajes, montañas y arroyos como punto (config/places_added.json)."""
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
        prov = PROVINCES[int(f["properties"]["pro_ine"])]
        out.append({"n": names[code], "k": "municipio", "z": zid, "c": code, "p": prov, "part": round(float(min(1.0, mask.sum() * ha / total)), 2)})
    n_monte = 0
    for f in iepnb(f"{zid}_montes", "propiedad_montes:propiedad_montes_2025", g):
        mask = burn(g, [(f["geometry"], 1)], "uint8") > 0
        each = [n for n in map(bp.tidy, re.split(r",| y ", re.sub(r" y otros$", "", f["properties"]["monte"], flags=re.I), flags=re.I)) if bp.usable(n)]
        if not f["properties"]["es_mup"] or mask.sum() * ha < 5 or not each:
            continue
        n_monte += 1
        layers["monte"][mask] = n_monte
        town = names[int(np.bincount(layers["municipio"][mask]).argmax())]
        out += [{"n": name, "k": "monte", "z": zid, "c": n_monte, "m": town} for name in each]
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
    path = CONFIG_DIR / "places_added.json"
    others = [o for o in json.loads(path.read_text(encoding="utf-8"))["lugares"] if o["z"] != zid] if path.exists() else []
    out = [o for o in out if core_key(o["n"])]
    body = ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in [*others, *out])
    path.write_text('{"fuentes": "Nomenclátor Geográfico Básico de España y límites municipales (IGN)", "lugares": [\n' + body + "\n]}\n",
                    encoding="utf-8")
    print(len(names) - 1, "municipios,", n_monte, "montes y", sum(o["k"] == "paraje" for o in out), "parajes;", seen_kinds)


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
    new = zone_normals(zid, cfg)
    if sh.ADDED_ZONES_PATH.exists():
        old = dict(np.load(sh.ADDED_ZONES_PATH, allow_pickle=False).items())
        keep = old["zones"] != zid
        new = {k: np.concatenate([old[k][keep], v]) for k, v in new.items()}
    np.savez_compressed(sh.ADDED_ZONES_PATH, **new)
    print("Pon esta huella en model/shadow.py: ADDED_ZONES_SHA256 =", sh.file_sha256(sh.ADDED_ZONES_PATH))
    print(f"comprobado con {known} (diferencia máxima {worst:.1e})")


def elevation_shift(zid: str) -> float:
    """Metros que hay que sumar a la altitud para que signifique lo mismo que en Guadarrama, donde se hizo la fórmula.

    Sale solo del clima de 2016 a 2025: la diferencia de temperatura media, con las dos comarcas llevadas a nivel del mar.
    En el norte húmedo los boletus salen mucho más abajo porque hace el mismo fresco. docs/knowledge/expansion/NAVARRA.md, apartado 3.
    """
    import gzip

    def at_sea_level(z: str) -> float:
        d = json.load(gzip.open(DATA_DIR / "climate" / f"{z}_2016_2025.json.gz"))
        i = d["fields"].index("temp_2m_c")
        return float(np.mean([r[i] for r in d["records"].values() if r[i] is not None])) + 0.0065 * float(d["elevation_m"])

    return (np.mean([at_sea_level("guadarrama_lozoya"), at_sea_level("alto_guadarrama")]) - at_sea_level(zid)) / 0.0065


def altitud(zid: str, cfg) -> None:
    print(f"elevation_shift_m: {round(elevation_shift(zid), -1):.0f}  # ponlo en config/madrid_zones.yaml; ahora hay {cfg.elevation_shift_m:.0f}")


STEPS = {"relieve": relieve, "geologia": geologia, "bosque": bosque, "pasto": pasto, "incendios": incendios,
         "permisos": permisos, "accesos": accesos, "lugares": lugares, "clima": clima, "altitud": altitud, "modelo": modelo}


def main() -> None:
    zid, steps = sys.argv[1], sys.argv[2:]
    cfg = load_zones_config(include_hidden=True)[zid]  # también las que aún no se enseñan
    for s in steps:
        print(f"== {s}")
        STEPS[s](zid, cfg)


if __name__ == "__main__":
    main()

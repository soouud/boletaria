"""Vector polygon rasterization for official MFE25 (MITECO) and IDEM Madrid (MUP / Parque Nacional) GeoJSONs.

Uses matplotlib.path.Path for dependency-free polygon rasterization onto an EPSG:25830 GridSpec.
"""

import json
from pathlib import Path
import struct
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from matplotlib.path import Path as MplPath
import numpy as np
from scipy.ndimage import distance_transform_edt

from .crs import wgs84_to_utm30n
from .io import GridSpec

# Official IFN / MFE25 numeric species codes mapped to our internal HOST_CODES
MFE25_CODE_TO_HOST: Dict[int, int] = {
    21: 1,  # Pinus sylvestris
    22: 1,  # Pinus uncinata
    23: 1,  # Pinus pinea
    24: 1,  # Pinus halepensis
    25: 1,  # Pinus nigra
    26: 1,  # Pinus pinaster
    28: 1,  # Pinus radiata
    41: 2,  # Quercus robur
    42: 2,  # Quercus petraea
    43: 2,  # Quercus pyrenaica (rebollo/melojo)
    44: 2,  # Quercus faginea
    72: 3,  # Castanea sativa (castaño)
    71: 4,  # Fagus sylvatica (haya)
    45: 5,  # Quercus ilex (encina)
    46: 5,  # Quercus suber (alcornoque)
    257: 6, # Cistus ladanifer (jara pringosa)
}


def map_mfe25_properties_to_host(props: Dict[str, Any]) -> int:
    """Map MFE25 / IDECyL GESFOR feature attributes (Sp1/c_sp1_id/etc.) to internal host_id [0..6]."""
    for key in (
        "Sp1", "SP1", "sp1", "COD_SP1", "especie_1", "c_sp1_id",
        "Sp2", "SP2", "c_sp2_id",
        "Sp3", "SP3", "c_sp3_id",
    ):
        val = props.get(key)
        if val is not None:
            try:
                code = int(float(str(val).strip()))
                if code in MFE25_CODE_TO_HOST:
                    return MFE25_CODE_TO_HOST[code]
            except ValueError:
                pass

    # Fallback text matching on species/formation name
    text_blob = " ".join(
        str(props.get(k, "")).lower()
        for k in ("NomSp1", "NOM_SP1", "especie", "formacion", "uso", "d_leyen")
    )
    if "sylvestris" in text_blob or "pino albar" in text_blob or "pino silvestre" in text_blob or "pinaster" in text_blob or "pinar" in text_blob:
        return 1
    if "pyrenaica" in text_blob or "melojo" in text_blob or "rebollo" in text_blob or "roble" in text_blob:
        return 2
    if "castanea" in text_blob or "castaño" in text_blob:
        return 3
    if "fagus" in text_blob or "haya" in text_blob or "hayedo" in text_blob:
        return 4
    if "ilex" in text_blob or "encina" in text_blob or "suber" in text_blob:
        return 5
    if "cistus" in text_blob or "jara" in text_blob or "jaral" in text_blob:
        return 6
    return 0


def map_mfe25_properties_to_fcc(props: Dict[str, Any]) -> Optional[float]:
    """Extract canopy cover percentage (FCC 0..100) from MFE25 / IDECyL GESFOR attributes."""
    for key in ("d_cubta", "FCC", "fcc", "fcc_arb", "FCCARB"):
        val = props.get(key)
        if val is not None:
            try:
                f = float(str(val).strip().replace(",", "."))
                if 0.0 <= f <= 100.0:
                    return f
            except ValueError:
                pass
    fcc_cls = props.get("c_fcc_id")
    if fcc_cls is not None:
        # Standard IFN/MFE FCC class codes (1:<5%, 2:5-10%, 3:10-20%, 4:20-40%, 5:40-70%, 6:>70%)
        cls_map = {1: 4.0, 2: 8.0, 3: 15.0, 4: 30.0, 5: 55.0, 6: 80.0, 7: 88.0}
        try:
            c = int(float(str(fcc_cls).strip()))
            if c in cls_map:
                return cls_map[c]
        except ValueError:
            pass
    return None


def _extract_polygons_with_holes(geometry: Dict[str, Any]) -> List[List[List[Tuple[float, float]]]]:
    """Return list of polygons, each as [outer_ring, hole1, hole2, ...]."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates", [])
    polys: List[List[List[Tuple[float, float]]]] = []
    if gtype == "Polygon" and coords:
        polys.append([[(float(p[0]), float(p[1])) for p in ring] for ring in coords if len(ring) >= 3])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly:
                polys.append([[(float(p[0]), float(p[1])) for p in ring] for ring in poly if len(ring) >= 3])
    return [p for p in polys if p]


def _polygon_mask_on_grid(
    rings: List[List[Tuple[float, float]]],
    grid: GridSpec,
    x_grid: np.ndarray,
    y_grid: np.ndarray,
    coords_are_wgs84: bool,
) -> Optional[Tuple[int, int, int, int, np.ndarray]]:
    """Rasterize one polygon (outer ring + optional interior holes) onto grid sub-window."""
    outer = np.asarray(rings[0], dtype=np.float64)
    if coords_are_wgs84:
        ux, uy = wgs84_to_utm30n(outer[:, 0], outer[:, 1])
        outer_xy = np.column_stack([ux, uy])
    else:
        outer_xy = outer

    min_x, min_y = float(np.min(outer_xy[:, 0])), float(np.min(outer_xy[:, 1]))
    max_x, max_y = float(np.max(outer_xy[:, 0])), float(np.max(outer_xy[:, 1]))
    if max_x < grid.min_x or min_x > grid.max_x or max_y < grid.min_y or min_y > grid.max_y:
        return None

    r_top, c_left = grid.xy_to_rowcol(min_x, max_y)
    r_bot, c_right = grid.xy_to_rowcol(max_x, min_y)
    r0 = max(0, int(np.floor(r_top)))
    r1 = min(grid.height, int(np.ceil(r_bot)) + 1)
    c0 = max(0, int(np.floor(c_left)))
    c1 = min(grid.width, int(np.ceil(c_right)) + 1)
    if r0 >= r1 or c0 >= c1:
        return None

    sub_x = x_grid[r0:r1, c0:c1]
    sub_y = y_grid[r0:r1, c0:c1]
    sample_pts = np.column_stack([sub_x.ravel(), sub_y.ravel()])
    mask = MplPath(outer_xy).contains_points(sample_pts).reshape(sub_x.shape)

    if len(rings) > 1 and np.any(mask):
        for hole in rings[1:]:
            h_arr = np.asarray(hole, dtype=np.float64)
            if coords_are_wgs84:
                hux, huy = wgs84_to_utm30n(h_arr[:, 0], h_arr[:, 1])
                h_xy = np.column_stack([hux, huy])
            else:
                h_xy = h_arr
            in_hole = MplPath(h_xy).contains_points(sample_pts).reshape(sub_x.shape)
            mask &= ~in_hole

    return r0, r1, c0, c1, mask


def rasterize_geojson_polygons(
    geojson: Dict[str, Any],
    grid: GridSpec,
    value_fn: Callable[[Dict[str, Any]], Optional[float]],
    default_value: float = 0.0,
    coords_are_wgs84: bool = True,
) -> np.ndarray:
    """Rasterize GeoJSON Polygon/MultiPolygon features (with holes) onto `grid` (EPSG:25830)."""
    out = np.full((grid.height, grid.width), default_value, dtype=np.float32)
    x_grid, y_grid = grid.meshgrid_xy()

    for feat in geojson.get("features", []):
        props = feat.get("properties") or {}
        val = value_fn(props)
        if val is None:
            continue
        geom = feat.get("geometry") or {}
        for rings in _extract_polygons_with_holes(geom):
            res = _polygon_mask_on_grid(rings, grid, x_grid, y_grid, coords_are_wgs84)
            if res is None:
                continue
            r0, r1, c0, c1, mask = res
            out[r0:r1, c0:c1][mask] = float(val)

    return out


def _match_species_name_to_host(sp_name: str) -> int:
    s = sp_name.strip().lower()
    if not s or s in ("0", "none", "sin especie arbórea", "sin especie arborea", "sin dato", "sin datos"):
        return 0
    if "pinus sylvestris" in s or "pinus pinaster" in s or "pinus nigra" in s or "pinus uncinata" in s or "pinus pinea" in s:
        return 1
    if "quercus pyrenaica" in s or "quercus petraea" in s or "quercus robur" in s or "quercus faginea" in s:
        return 2
    if "castanea sativa" in s or "castañ" in s:
        return 3
    if "fagus sylvatica" in s or "hayedo" in s:
        return 4
    if "quercus ilex" in s or "quercus suber" in s or "quercus rotundifolia" in s or "encinar" in s:
        return 5
    if "cistus" in s or "jaral" in s:
        return 6
    return 0


def map_idem_mtforest_properties(props: Dict[str, Any]) -> Tuple[int, float]:
    """Map official IDEM Mapa de Terreno Forestal (MFE25-IFN4 + LiDAR 2024) attributes to (host_id, fcc_pct)."""
    host_id = 0
    for key in ("DS_SP1", "DS_SP2", "DS_SP3", "DS_FORARB"):
        val = props.get(key)
        if val:
            hid = _match_species_name_to_host(str(val))
            if hid > 0:
                host_id = hid
                break

    # Understory Cistus ladanifer jarales when no ectomycorrhizal tree host dominates
    if host_id == 0:
        for key in ("DS_FORMAT", "DS_FORMAT2"):
            val = str(props.get(key) or "").lower()
            if "jaral" in val or "cistus" in val:
                host_id = 6
                break

    fcc_val = None
    for key in ("NM_FCC_L24", "NM_FCC_L16", "NM_FCC_L10"):
        raw = props.get(key)
        if raw is not None:
            try:
                fv = float(raw)
                if 0.0 <= fv <= 100.0:
                    fcc_val = fv
                    break
            except (TypeError, ValueError):
                pass
    if fcc_val is None:
        uso = str(props.get("DS_USOSSUE") or "").lower()
        if "denso" in uso:
            fcc_val = 65.0
        elif "ralo" in uso:
            fcc_val = 28.0
        else:
            fcc_val = 10.0

    # Dense Cistus scrubland (<2.5m) has low tree LiDAR FCC (>3m) despite strong litter shading
    if host_id == 6:
        fcc_val = max(fcc_val, 52.0)

    return host_id, float(np.clip(fcc_val, 0.0, 98.0))


_OPEN_HARD_EXCLUDE_TOKENS = (
    "artificial",
    "urban",
    "agua",
    "embalse",
    "humedal",
    "escasa o nula",
    "improductiv",
    "roqued",
    "cultiv",
    "regad",
    "agrícol",
    "agricol",
    "incendio",
    "quemad",
    "cortafuego",
    "galer",
    "ribera",
    "plantaci",
    "choper",
    "eucalipt",
)
_DENSE_SCRUB_TOKENS = (
    "piornal",
    "enebral",
    "sabinar",
    "brezal",
    "jaral",
    "cistus",
    "codesar",
    "helechal",
    "piorno",
    "espinar",
    "rosaceae",
    "zarzal",
    "orlas",
)
_OPEN_SCRUB_PASTURE_TOKENS = (
    "tomillar",
    "labiadas",
    "pastizal leñoso",
    "pastizal lenoso",
    "estepa",
    "retamar",
    "erial",
    "barbecho",
    "cantues",
    "aliagar",
    "aulagar",
)
_DEHESA_BROADLEAF_SP = {41, 42, 43, 44, 45, 46, 72}


def _safe_float_prop(props: Dict[str, Any], keys: Iterable[str]) -> Optional[float]:
    for key in keys:
        raw = props.get(key)
        if raw is None or raw == "":
            continue
        try:
            v = float(str(raw).strip().replace(",", "."))
            if np.isfinite(v):
                return v
        except (TypeError, ValueError):
            continue
    return None


def map_mfe_ff_uso_to_open_habitat(props: Dict[str, Any]) -> int:
    """Map MITECO Foto Fija MFE (`foto_fija_mfe:ff_uso`) attributes to `open_habitat_id` [0..4].

    Strictly returns 0 for artificial/urban, water, wetlands, agricultural/irrigated crops,
    bare rock/improductivo, burnt areas, dense scrubland, and closed woodland (FCC >= 35%).
    """
    cla_id_raw = _safe_float_prop(props, ("id_claifn", "CD_CLAIFN"))
    cla_id = int(round(cla_id_raw)) if cla_id_raw is not None else -1
    if cla_id in (200, 300, 500, 143, 151, 152):
        return 0

    tipestr = str(props.get("nb_tipestr") or "").strip().lower()
    claifin = str(props.get("nb_claifin") or props.get("DS_CLAIFN") or "").strip().lower()
    clamfe = str(props.get("descr_clamfe") or "").strip().lower()
    forher = str(props.get("nb_forher") or props.get("DS_FORHER") or "").strip().lower()
    fmt = " ".join(
        str(props.get(k) or "").strip().lower()
        for k in ("nb_format", "nb_format2", "DS_FORMAT", "DS_FORMAT2")
    )
    lulucf = str(props.get("nb_lulucf_nivel1") or "").strip().lower()
    blob = f"{tipestr} {claifin} {clamfe} {lulucf}"

    if any(tok in blob for tok in _OPEN_HARD_EXCLUDE_TOKENS):
        return 0

    fcc = _safe_float_prop(props, ("nm_fccarb", "NM_FCC_L24", "NM_FCC_L16", "NM_FCC_L10"))
    if fcc is not None and fcc >= 35.0:
        return 0

    # 4: Prado fresco / pastizal subalpino (alpine or wet meadows)
    if "prado" in tipestr or "prado" in claifin or "alta mo" in forher or "subalpin" in forher or "alpino" in forher:
        return 4

    # 1: Pastizal seco / herbazal (prime Eryngium campestre grassland)
    if (
        (cla_id == 142 and "matorral" not in tipestr)
        or (tipestr == "herbazal-pastizal")
        or ("herbazal" in tipestr and "arbolado" not in tipestr and "matorral" not in tipestr)
    ):
        if "alta mo" in forher:
            return 4
        return 1

    # 3: Dehesa o arbolado claro (FCC < 35%)
    sp1_raw = _safe_float_prop(props, ("id_sp1", "c_sp1_id"))
    sp1 = int(round(sp1_raw)) if sp1_raw is not None else 0
    if "dehesa" in blob or "adehesad" in blob:
        return 3
    if cla_id == 121:  # Monte con arbolado ralo
        if fcc is None or fcc < 35.0:
            # Pine thickets or dense scrub under open pines are poorer than broadleaf dehesa,
            # only classify sparse broadleaf/mixed stands or grassy ralo as open dehesa
            if sp1 in _DEHESA_BROADLEAF_SP or "herbazal" in forher or "pastizal" in forher:
                return 3
            return 0
        return 0
    if "herbazal-pastizal con arbolado disperso" in tipestr:
        return 3 if (fcc is not None and fcc >= 10.0) else 2
    if cla_id == 171:  # Arbolado disperso
        if any(tok in fmt for tok in _DENSE_SCRUB_TOKENS):
            return 0
        return 3 if (fcc is not None and fcc >= 10.0) else 2
    if cla_id == 111 and fcc is not None and fcc < 35.0 and sp1 in _DEHESA_BROADLEAF_SP:
        return 3

    # 2: Pastizal-matorral / erial / open low Mediterranean scrub-pasture mosaic
    if "pastizal-matorral" in tipestr:
        return 0 if any(tok in fmt for tok in _DENSE_SCRUB_TOKENS) else 2
    if cla_id == 141 or "matorral" in tipestr or "arbusted" in tipestr:
        if any(tok in fmt for tok in _DENSE_SCRUB_TOKENS):
            return 0
        if any(tok in fmt for tok in _OPEN_SCRUB_PASTURE_TOKENS) or "herbazal" in forher or "pastizal" in forher:
            return 2
        return 0

    return 0


def map_idem_mtforest_to_open_habitat(props: Dict[str, Any]) -> int:
    """Map official IDEM Mapa de Terreno Forestal (Madrid) attributes to `open_habitat_id` [0..4]."""
    cla = str(props.get("DS_CLAIFN") or "").strip().lower()
    uso = str(props.get("DS_USOSSUE") or "").strip().lower()
    forher = str(props.get("DS_FORHER") or "").strip().lower()
    fmt = " ".join(str(props.get(k) or "").strip().lower() for k in ("DS_FORMAT", "DS_FORMAT2"))
    blob = f"{cla} {uso}"

    if any(tok in blob for tok in _OPEN_HARD_EXCLUDE_TOKENS):
        return 0

    fcc = _safe_float_prop(props, ("NM_FCC_L24", "NM_FCC_L16", "NM_FCC_L10"))
    if fcc is not None and fcc >= 35.0:
        return 0

    if "alta mo" in forher or "prado" in cla:
        return 4
    if "herbazal o pastizal" in cla or "herbazal/pastizal" in forher:
        if "desarbolado con arbolado disperso" in uso or "arbolado ralo" in uso:
            return 3
        if "arbolado denso" in uso:
            return 0
        return 1
    if "dehesa" in cla:
        return 3
    if "arbolado ralo" in uso or "desarbolado con arbolado disperso" in uso:
        sp1 = str(props.get("DS_SP1") or "").lower()
        if any(tok in fmt for tok in _DENSE_SCRUB_TOKENS) and "quercus" not in sp1:
            return 0
        if "quercus" in sp1 or "castanea" in sp1 or "herbazal" in forher:
            return 3
        return 0
    if "matorral" in cla or "desarbolado" in uso:
        if any(tok in fmt for tok in _DENSE_SCRUB_TOKENS):
            return 0
        if any(tok in fmt for tok in _OPEN_SCRUB_PASTURE_TOKENS):
            return 2
    return 0


def map_clc_siose_to_open_habitat(code_or_label: Any) -> int:
    """Map CORINE Land Cover (CLC2018) numeric codes or SIOSE land-cover labels to `open_habitat_id` [0..4]."""
    if code_or_label is None:
        return 0
    raw = str(code_or_label).strip()
    if not raw:
        return 0
    # Numeric CORINE CLC code (e.g. 231, 321, 322, 323, 243, 244, "3.2.1")
    digits = raw.replace(".", "")
    if digits.isdigit():
        c = int(digits)
        if c == 321:
            return 1  # Natural grasslands -> pastizal_seco
        if c in (322, 323):
            return 2  # Moors/heathland/sclerophyllous scrub-pasture -> pastizal_matorral_erial
        if c in (243, 244):
            return 3  # Agro-forestry / dehesa -> dehesa_abierta
        if c == 231:
            return 4  # Pastures / prados -> prado_fresco
        return 0  # 1xx urban/roads, 21x-22x crops/irrigated, 31x forest, 33x rock/burnt, 4xx/5xx water

    s = raw.lower()
    if any(tok in s for tok in _OPEN_HARD_EXCLUDE_TOKENS) or "bosque" in s or "arbolado denso" in s:
        return 0
    if "prado" in s or "alta mont" in s or "subalpin" in s:
        return 4
    if "dehesa" in s or "agroforest" in s:
        return 3
    if "pastizal-matorral" in s or "erial" in s or "barbecho" in s or "matorral" in s:
        return 2
    if "pastizal" in s or "herbazal" in s:
        return 1
    return 0


def ingest_idem_mtforest_geojson(
    geojson_path: Path,
    grid: GridSpec,
    coords_are_wgs84: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rasterize IDEM Mapa de Terreno Forestal GeoJSON onto `grid` in one pass.

    Returns (host_id, fcc_pct, forest_covered_mask).
    """
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)

    host_out = np.zeros((grid.height, grid.width), dtype=np.float32)
    fcc_out = np.zeros((grid.height, grid.width), dtype=np.float32)
    covered = np.zeros((grid.height, grid.width), dtype=bool)
    x_grid, y_grid = grid.meshgrid_xy()

    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        host_id, fcc_val = map_idem_mtforest_properties(props)
        geom = feat.get("geometry") or {}
        for rings in _extract_polygons_with_holes(geom):
            res = _polygon_mask_on_grid(rings, grid, x_grid, y_grid, coords_are_wgs84)
            if res is None:
                continue
            r0, r1, c0, c1, mask = res
            host_out[r0:r1, c0:c1][mask] = float(host_id)
            fcc_out[r0:r1, c0:c1][mask] = float(fcc_val)
            covered[r0:r1, c0:c1][mask] = True

    return host_out, fcc_out, covered


def map_idem_lithology_properties(props: Dict[str, Any]) -> Tuple[float, float, bool]:
    """Map IDEM Litologia 1:50.000 attributes to (soil_ph, soil_sand_pct, is_water)."""
    desc = str(props.get("DS_DESCRIPCION") or "").lower()
    clase = str(props.get("DS_CLASE") or "").lower()
    blob = f"{clase} {desc}"

    if "embalse" in blob or "agua" in blob:
        return 6.8, 0.0, True
    if any(k in blob for k in ("caliz", "dolom", "marga", "marmol", "mármol", "yeso")):
        return 7.65, 34.0, False
    if "lehm" in blob:
        return 5.25, 72.0, False
    if any(k in blob for k in ("granit", "granít", "aplit", "porfid", "pórfid", "cuarzo")):
        return 5.20, 64.0, False
    if any(k in blob for k in ("neis", "gneis", "esquist", "pizarr", "cuarcit", "migmat", "metamorf")):
        return 5.10, 52.0, False
    if any(k in blob for k in ("arcosa", "arena", "morrena", "canchal", "terraza", "coluvion", "cono")):
        return 5.65, 60.0, False
    if "encharcamiento" in blob or "nava" in blob or "lecho" in blob:
        return 5.80, 48.0, False
    return 5.55, 55.0, False


def map_idecyl_lithology(description: str) -> Tuple[float, float]:
    """(soil_ph, soil_sand_pct) from a Castilla y León geological unit, on the same scale used for Madrid.

    Units list rocks by importance ("Arenas, areniscas y niveles carbonatados"): the first one decides.
    Mixed sandy/detrital calcareous units ("Calizas arenosas, areniscas y margas", Purbeck/Weald facies)
    weather into leached neutral-acidic topsoils under montane forest and are kept separate from pure karst
    limestones and dolomites.
    """
    text = str(description or "").strip().lower()
    first = text.split(",")[0].split(" y ")[0]
    if "agua" in first:
        return 6.8, 0.0
    if any(k in first for k in ("caliza", "dolom", "carniola", "marga", "yeso")):
        detrital = (
            "arenos", "arenisca", "arena", "conglomerad", "cuarcit",
            "pizarr", "cuarzo", "granit", "neis", "esquist", "silic", "lutit",
        )
        if "arenos" in first or any(k in text for k in detrital):
            return 6.15, 48.0
        return 7.65, 34.0
    if any(k in first for k in ("neis", "esquist", "pizarr", "cuarcita", "migmat")):
        return 5.10, 52.0
    if any(k in first for k in ("biot", "micas", "ídem", "idem", "pórfid", "porfid", "granit", "cuarzo")):
        return 5.20, 64.0
    if any(k in first for k in ("aren", "conglomerad", "grava", "canto", "bloque", "alternancia")):
        return 5.65, 60.0
    if any(k in first for k in ("arcilla", "limo", "lutita")):
        return 5.80, 48.0
    return 5.55, 55.0


def soil_under_trees(host_id: np.ndarray, soil_ph: np.ndarray, soil_sand_pct: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(pH, sand, cells changed): wooded cells that the rock map paints as water take the soil of the nearest dry cell.

    A river drawn as a patch, or the shore of a reservoir, is «water» (sand 0) in the rock map while the forest map has trees.
    With that pH three boletus scored 0 there. Water without trees stays as it is. NaN = no data.
    """
    ph, sand = soil_ph.copy(), soil_sand_pct.copy()
    dry = np.isfinite(sand) & (sand > 0)
    wrong = (sand == 0) & (host_id > 0.5)
    if wrong.any() and dry.any():
        near = distance_transform_edt(~dry, return_distances=False, return_indices=True)
        r, c = near[0][wrong], near[1][wrong]
        ph[wrong], sand[wrong] = ph[r, c], sand[r, c]
    return ph, sand, wrong


def ingest_idem_lithology_geojson(
    geojson_path: Path,
    grid: GridSpec,
    coords_are_wgs84: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Rasterize IDEM Litologia 1:50.000 onto `grid`.

    Returns (soil_ph, soil_sand_pct, is_water, in_madrid_mask).
    """
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)

    ph_out = np.full((grid.height, grid.width), np.nan, dtype=np.float32)
    sand_out = np.full((grid.height, grid.width), np.nan, dtype=np.float32)
    water_out = np.zeros((grid.height, grid.width), dtype=bool)
    in_madrid = np.zeros((grid.height, grid.width), dtype=bool)
    x_grid, y_grid = grid.meshgrid_xy()

    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        ph_val, sand_val, is_water = map_idem_lithology_properties(props)
        geom = feat.get("geometry") or {}
        for rings in _extract_polygons_with_holes(geom):
            res = _polygon_mask_on_grid(rings, grid, x_grid, y_grid, coords_are_wgs84)
            if res is None:
                continue
            r0, r1, c0, c1, mask = res
            ph_out[r0:r1, c0:c1][mask] = float(ph_val)
            sand_out[r0:r1, c0:c1][mask] = float(sand_val)
            water_out[r0:r1, c0:c1][mask] = is_water
            in_madrid[r0:r1, c0:c1][mask] = True

    return ph_out, sand_out, water_out, in_madrid


def ingest_idem_legal_layers(
    pn_geojson_path: Optional[Path],
    mup_geojson_path: Optional[Path],
    grid: GridSpec,
    base_legal: np.ndarray,
    in_madrid_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Apply official IDEM Parque Nacional (0=Prohibido) and Montes de Utilidad Publica (1=Regulado).

    Only a rough base: it bans the whole Park and misses the Hayedo de Montejo. The served layer is
    `legal.npz`, built on top of this one by scripts/build_legal_layers.py.
    """
    updated = base_legal.copy()
    if in_madrid_mask is not None:
        # Inside Madrid start from 2 (general regime) before applying official MUP and PN polygons
        updated = np.where(in_madrid_mask, 2.0, updated).astype(np.float32)

    if mup_geojson_path is not None and mup_geojson_path.exists():
        with open(mup_geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        mup_mask = rasterize_geojson_polygons(
            gj, grid, value_fn=lambda _p: 1.0, default_value=0.0, coords_are_wgs84=False
        )
        updated[mup_mask > 0.5] = 1.0

    if pn_geojson_path is not None and pn_geojson_path.exists():
        with open(pn_geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        pn_mask = rasterize_geojson_polygons(
            gj,
            grid,
            value_fn=lambda p: 1.0 if str(p.get("CD_ZONA", "")).upper() == "PN" else None,
            default_value=0.0,
            coords_are_wgs84=False,
        )
        updated[pn_mask > 0.5] = 0.0

    return updated


def ingest_mfe25_geojson(geojson_path: Path, grid: GridSpec, coords_are_wgs84: bool = True) -> np.ndarray:
    """Load an MFE25 GeoJSON file and rasterize host_id onto `grid`."""
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    return rasterize_geojson_polygons(
        gj,
        grid,
        value_fn=lambda props: float(map_mfe25_properties_to_host(props)),
        default_value=0.0,
        coords_are_wgs84=coords_are_wgs84,
    )


def ingest_legal_geojson(
    geojson_path: Path,
    grid: GridSpec,
    zone_code: int,
    base_legal: np.ndarray,
    coords_are_wgs84: bool = True,
) -> np.ndarray:
    """Overlay an official IDEM Parque Nacional (zone_code=0) or MUP/Coto (zone_code=1) GeoJSON onto base_legal."""
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    mask = rasterize_geojson_polygons(
        gj,
        grid,
        value_fn=lambda _props: 1.0,
        default_value=0.0,
        coords_are_wgs84=coords_are_wgs84,
    )
    updated = base_legal.copy()
    updated[mask > 0.5] = float(zone_code)
    return updated


def _read_dbf_records(dbf_path: Path) -> List[Dict[str, str]]:
    """Minimal pure-Python DBF reader (supports standard dBASE III/IV shapefiles)."""
    with open(dbf_path, "rb") as f:
        header = f.read(32)
        num_records, header_len, record_len = struct.unpack("<IHH", header[4:12])
        fields = []
        while f.tell() < header_len - 1:
            desc = f.read(32)
            if not desc or desc[0] == 0x0D:
                break
            name = desc[:11].split(b"\x00", 1)[0].decode("latin1").strip()
            ftype = chr(desc[11])
            flen = desc[16]
            fields.append((name, ftype, flen))

        f.seek(header_len)
        records: List[Dict[str, str]] = []
        for _ in range(num_records):
            raw = f.read(record_len)
            if not raw or len(raw) < record_len:
                break
            if raw[0] == 0x2A:  # deleted record
                records.append({})
                continue
            pos = 1
            row: Dict[str, str] = {}
            for name, _ftype, flen in fields:
                val = raw[pos : pos + flen].decode("latin1", errors="ignore").strip()
                row[name] = val
                pos += flen
            records.append(row)
    return records


def ingest_mfe25_shapefile(
    shp_path: Path,
    grid: GridSpec,
    coords_are_wgs84: bool = False,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Pure-Python ESRI Shapefile (.shp + .dbf) rasterizer for official MITECO MFE25 Madrid.

    Returns (host_id_raster, fcc_raster_or_None) aligned directly to `grid` (EPSG:25830).
    """
    dbf_path = shp_path.with_suffix(".dbf")
    records = _read_dbf_records(dbf_path)

    host_out = np.zeros((grid.height, grid.width), dtype=np.float32)
    fcc_out = np.full((grid.height, grid.width), np.nan, dtype=np.float32)
    has_fcc = False
    x_grid, y_grid = grid.meshgrid_xy()

    with open(shp_path, "rb") as f:
        file_hdr = f.read(100)
        if len(file_hdr) < 100:
            raise ValueError(f"Invalid shapefile header: {shp_path}")

        rec_idx = 0
        while True:
            rec_hdr = f.read(8)
            if len(rec_hdr) < 8:
                break
            _rec_num, content_words = struct.unpack(">II", rec_hdr)
            content = f.read(content_words * 2)
            props = records[rec_idx] if rec_idx < len(records) else {}
            rec_idx += 1

            if len(content) < 4:
                continue
            shape_type = struct.unpack("<I", content[:4])[0]
            # 5 = Polygon, 15 = PolygonZ, 25 = PolygonM
            if shape_type not in (5, 15, 25) or len(content) < 44:
                continue

            min_x, min_y, max_x, max_y = struct.unpack("<4d", content[4:36])
            if coords_are_wgs84:
                ux0, uy0 = wgs84_to_utm30n(min_x, min_y)
                ux1, uy1 = wgs84_to_utm30n(max_x, max_y)
                b_min_x, b_min_y, b_max_x, b_max_y = float(ux0), float(uy0), float(ux1), float(uy1)
            else:
                b_min_x, b_min_y, b_max_x, b_max_y = min_x, min_y, max_x, max_y

            # Fast bbox reject against target grid
            if b_max_x < grid.min_x or b_min_x > grid.max_x or b_max_y < grid.min_y or b_min_y > grid.max_y:
                continue

            host_val = float(map_mfe25_properties_to_host(props))
            fcc_raw = props.get("FCCARB") or props.get("FccArb") or props.get("FCC_ARB") or props.get("FCCTOT") or props.get("FccTot")
            fcc_val = None
            if fcc_raw:
                try:
                    fv = float(fcc_raw.replace(",", "."))
                    if 0.0 <= fv <= 100.0:
                        fcc_val = fv
                        has_fcc = True
                except ValueError:
                    pass

            if host_val == 0.0 and fcc_val is None:
                continue

            num_parts, num_points = struct.unpack("<II", content[36:44])
            parts_end = 44 + 4 * num_parts
            parts = list(struct.unpack(f"<{num_parts}I", content[44:parts_end]))
            pts_bytes = content[parts_end : parts_end + 16 * num_points]
            pts_all = np.frombuffer(pts_bytes, dtype="<f8").reshape((num_points, 2))

            if coords_are_wgs84:
                ux, uy = wgs84_to_utm30n(pts_all[:, 0], pts_all[:, 1])
                pts_all = np.column_stack([ux, uy])

            r_top, c_left = grid.xy_to_rowcol(b_min_x, b_max_y)
            r_bot, c_right = grid.xy_to_rowcol(b_max_x, b_min_y)
            r0 = max(0, int(np.floor(r_top)))
            r1 = min(grid.height, int(np.ceil(r_bot)) + 1)
            c0 = max(0, int(np.floor(c_left)))
            c1 = min(grid.width, int(np.ceil(c_right)) + 1)
            if r0 >= r1 or c0 >= c1:
                continue

            sub_x = x_grid[r0:r1, c0:c1]
            sub_y = y_grid[r0:r1, c0:c1]
            sample_pts = np.column_stack([sub_x.ravel(), sub_y.ravel()])

            # XOR rule across rings handles outer boundaries & interior holes cleanly
            poly_mask = np.zeros(sub_x.shape, dtype=bool)
            for p_i in range(num_parts):
                p_start = parts[p_i]
                p_end = parts[p_i + 1] if p_i + 1 < num_parts else num_points
                ring = pts_all[p_start:p_end]
                if len(ring) < 3:
                    continue
                ring_in = MplPath(ring).contains_points(sample_pts).reshape(sub_x.shape)
                poly_mask ^= ring_in

            if host_val > 0.0:
                host_out[r0:r1, c0:c1][poly_mask] = host_val
            if fcc_val is not None:
                fcc_out[r0:r1, c0:c1][poly_mask] = fcc_val

    return host_out, (fcc_out if has_fcc else None)

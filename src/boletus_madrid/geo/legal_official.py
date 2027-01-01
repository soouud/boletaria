"""Official legal layer: who may pick mushrooms where, taken only from official boundaries.

Lives in a small `legal.npz` next to each zone's `layers.npz` and always wins over the `legal_zone` stored
there (see `load_raster_stack`), so rebuilding the terrain stack cannot bring wrong boundaries back.

  legal_zone    0 = prohibited, 1 = regulated (permit), 2 = general regime
  legal_ref     code of the rule that decides the pixel; text in config/legal_refs.json (0 = no official rule)
  legal_autumn  1 = Restricted Use B inside the National Park: only compatible in autumn

Regenerate with scripts/build_legal_layers.py.
"""

from __future__ import annotations

from datetime import date
import json
from typing import Any, Dict, Optional

import numpy as np

from ..config import CONFIG_DIR, load_zones_config
from .io import GridSpec
from .vector_ingest import rasterize_geojson_polygons

REF_BANNED = 901  # reserve / Restricted Use A, from the Park's own "no picking" layer
REF_HAYEDO = 902
REF_PARK_NO_PLAN = 903  # inside the National Park without an approved picking plan
REF_UNVERIFIED_BAN = 904  # prohibited in the old approximate layer; no official source either way
REF_UNLISTED = 905  # marked as regulated in the old layer but in no official coto nor public forest
REF_NO_PERMITS = 906  # official coto that issues no permits at the moment
REF_URBION_RESERVE = 907  # Natural Park reserve zone: its rules do not mention mushrooms either way
REF_IRUELAS_RESERVE = 908  # Nature Reserve: its reserve zone has no free access
REF_IRUELAS_FIRE = 909  # public forest 60, closed after the July 2026 wildfire
REF_PUBLIC_FOREST = 1000  # + catalogue number: Madrid public forest without a listed picking coto

# The Park's rules say "autumn season" without dates; the astronomical season is the strict reading.
AUTUMN_START = (9, 22)
AUTUMN_END = (12, 21)

_REFS: Optional[Dict[str, Dict[str, Any]]] = None


def load_legal_refs() -> Dict[str, Dict[str, Any]]:
    global _REFS
    if _REFS is None:
        # The second file: scripts/build_zone.py, for the comarcas without regional maps
        paths = (CONFIG_DIR / "legal_refs.json", CONFIG_DIR / "legal_refs_added.json")
        shown = load_zones_config()  # a permit of a comarca still hidden is not recognised
        _REFS = {k: v for p in paths if p.exists() for k, v in json.loads(p.read_text(encoding="utf-8"))["refs"].items()
                 if v.get("hidden_zone", "guadarrama_lozoya") in shown}
    return _REFS


def is_autumn(date_iso: str) -> bool:
    d = date.fromisoformat(str(date_iso)[:10])
    return AUTUMN_START <= (d.month, d.day) <= AUTUMN_END


def build_official_legal(
    grid: GridSpec,
    old_legal: np.ndarray,
    cotos: Dict,
    banned: Dict,
    park: Dict,
    protected_areas: Dict,
    zoning: Dict,
    public_forests: Dict,
    cyl_cotos: Dict,
    cyl_bans: Dict,
) -> Dict[str, np.ndarray]:
    """Combine official polygons. Nothing becomes pickable unless an official coto covers it.

    `cotos`, `cyl_cotos` and `cyl_bans` features carry a numeric `ref` property (key in config/legal_refs.json).
    The regional coto perimeters (`cyl_cotos`) do not cut out protected areas, so they rank below every ban
    and below the National Park's own map.
    """

    def burn(gj, value_fn, wgs84):
        return rasterize_geojson_polygons(gj, grid, value_fn, 0.0, coords_are_wgs84=wgs84)

    coto = np.rint(burn(cotos, lambda p: float(p["ref"]), True)).astype(int)
    cyl = np.rint(burn(cyl_cotos, lambda p: float(p["ref"]), False)).astype(int)
    cyl_ban = np.rint(burn(cyl_bans, lambda p: float(p["ref"]), False)).astype(int)
    in_park = burn(park, lambda p: 1.0, True) > 0.5
    ban = burn(banned, lambda p: 1.0, True) > 0.5
    hayedo = burn(
        protected_areas, lambda p: 1.0 if "Hayedo de Montejo" in str(p.get("DS_NOMBRE")) else None, False) > 0.5
    zone_b = burn(zoning, lambda p: 1.0 if str(p.get("CD_ZONIF")).strip() == "ZUR B" else None, False) > 0.5
    forest = np.rint(burn(public_forests, lambda p: float(p["CD_UP"]), False)).astype(int)

    # Never inherit legacy synthetic bans (0) from pilot_data.py: only official boundaries may prohibit.
    zone = np.rint(old_legal).astype(int)
    zone = np.where(zone == 0, 2, zone)
    ref = np.zeros(zone.shape, dtype=int)
    ref[zone == 1] = REF_UNLISTED
    in_forest = (zone == 1) & (forest > 0)
    ref[in_forest] = REF_PUBLIC_FOREST + forest[in_forest]
    # Order matters: each rule overrides the previous ones, prohibitions last
    for mask, new_zone, new_ref in (
        (cyl > 0, 1, cyl),
        (in_park, 0, REF_PARK_NO_PLAN),
        (coto > 0, 1, coto),
        (coto == REF_NO_PERMITS, 0, REF_NO_PERMITS),
        (ban, 0, REF_BANNED),
        (hayedo, 0, REF_HAYEDO),
        (cyl_ban > 0, 0, cyl_ban),
    ):
        zone[mask] = new_zone
        ref[mask] = new_ref[mask] if isinstance(new_ref, np.ndarray) else new_ref
    return {
        "legal_zone": zone.astype(np.float32),
        "legal_ref": ref.astype(np.float32),
        "legal_autumn": (zone_b & in_park & (zone == 1)).astype(np.float32),
    }

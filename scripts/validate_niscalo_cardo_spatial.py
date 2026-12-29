#!/usr/bin/env python3
"""Honest blind spatial benchmark for Níscalo (Lactarius deliciosus/sanguifluus) & Seta de cardo (Pleurotus eryngii).

Evaluates the production static habitat models (`compute_static_habitat`) and `landcover.npz` (`open_habitat_id`)
across all 8 active zones against real GBIF occurrences collected in `data/raw/niscalo_cardo_occurrences_eval_all.json`
and `data/raw/niscalo_cardo_occurrences_open.json` (strictly CC0 / CC-BY).

Design principles (zero sugarcoating, zero asymmetric inflation):
  - Primary metrics use exact single-pixel (50 m) sampling for BOTH presences and background.
  - Background: 2,000 uniform random pixels per zone (plus forest-only, pine-only, treeless-only, and
    open-habitat-only controls) sampled deterministically (`seed=20261229`).
  - Reports BOTH pooled ROC-AUC and zone-matched (stratified) ROC-AUC with 2,000-draw bootstrap 95% CIs
    to control for inter-zone observer-density bias (Madrid vs Castilla y León).
  - Reports BOTH all-records and unique-50m-pixel deduplicated metrics to expose spatial clustering / bioblitz
    pseudoreplication, plus `spatial_250m` (uncertainty <= 250 m) and `open_commercial` (CC0/CC-BY) subsets.
  - Reports symmetric 3x3 (150 m) max sensitivity (applied identically to presences AND background) alongside
    exact single-pixel metrics to separate 50 m GPS/boundary jitter from true habitat omissions.
  - Compares live (`fires=True`) vs pre-fire (`fires=False`) rasters to detect historical GBIF citations
    zeroed only by 2025-2026 wildfires.
  - Performs exhaustive forensic diagnosis of EVERY `cardo` citation, EVERY `host_cardo` (Eryngium campestre)
    citation falling on `open_habitat_id == 0` or `cardo_static == 0`, and EVERY `niscalo` citation falling on
    `niscalo_static == 0` (inspecting all raster layers, distance to nearest valid habitat, and cached MFE/IDEM
    source polygons where available).

Usage:
    PYTHONPATH=src python3 scripts/validate_niscalo_cardo_spatial.py
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.ndimage import distance_transform_edt, maximum_filter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.crs import wgs84_to_utm30n
from boletus_madrid.geo.io import GridSpec, load_raster_stack
from boletus_madrid.geo.pilot_data import (
    HOST_CODES,
    HOST_LABELS_ES,
    OPEN_HABITAT_CODES,
    OPEN_HABITAT_LABELS_ES,
)
from boletus_madrid.geo.vector_ingest import (
    map_idem_mtforest_to_open_habitat,
    map_mfe_ff_uso_to_open_habitat,
)
from boletus_madrid.model.suitability import compute_static_habitat

EVAL_ALL_PATH = DATA_DIR / "raw" / "niscalo_cardo_occurrences_eval_all.json"
OPEN_PATH = DATA_DIR / "raw" / "niscalo_cardo_occurrences_open.json"
OUT_PATH = DATA_DIR / "validation" / "niscalo_cardo_spatial_benchmark.json"
MFE_CACHE_DIR = DATA_DIR / "raw" / "landcover_oficial"
IDEM_CACHE_DIR = DATA_DIR / "raw" / "idem_forest"

BG_PER_ZONE = 2000
SEED = 20261229
N_BOOT = 2000
MADRID_ZONES = ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "sierra_oeste")


# ---------------------------------------------------------------------------
# Pure-Python GeoJSON polygon lookup (no optional shapely/rasterio dependency)
# ---------------------------------------------------------------------------

def _point_in_ring(x: float, y: float, ring: Sequence[Sequence[float]]) -> bool:
    """Ray-casting point-in-ring test."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    x1, y1 = float(ring[0][0]), float(ring[0][1])
    for i in range(1, n):
        x2, y2 = float(ring[i][0]), float(ring[i][1])
        if (y1 > y) != (y2 > y):
            denom = y2 - y1
            if denom != 0.0:
                x_int = x1 + (y - y1) * (x2 - x1) / denom
                if x < x_int:
                    inside = not inside
        x1, y1 = x2, y2
    return inside


def _point_in_polygon_coords(x: float, y: float, poly_coords: Sequence[Sequence[Sequence[float]]]) -> bool:
    if not poly_coords:
        return False
    if not _point_in_ring(x, y, poly_coords[0]):
        return False
    for hole in poly_coords[1:]:
        if _point_in_ring(x, y, hole):
            return False
    return True


def _geom_bbox(geom: Dict[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return None
    xs: List[float] = []
    ys: List[float] = []
    if gtype == "Polygon":
        rings = coords
    elif gtype == "MultiPolygon":
        rings = [ring for poly in coords for ring in poly]
    else:
        return None
    for ring in rings:
        for pt in ring:
            xs.append(float(pt[0]))
            ys.append(float(pt[1]))
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _point_in_geom(x: float, y: float, geom: Dict[str, Any]) -> bool:
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return False
    if gtype == "Polygon":
        return _point_in_polygon_coords(x, y, coords)
    if gtype == "MultiPolygon":
        for poly in coords:
            if _point_in_polygon_coords(x, y, poly):
                return True
    return False


class PolygonIndex:
    """Lightweight bbox-indexed GeoJSON polygon lookup for forensic miss diagnosis."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.is_wgs84 = False
        self.items: List[Tuple[Tuple[float, float, float, float], Dict[str, Any], Dict[str, Any]]] = []
        if not path.exists():
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        feats = data.get("features") or []
        for feat in feats:
            geom = feat.get("geometry")
            if not geom:
                continue
            bb = _geom_bbox(geom)
            if bb is None:
                continue
            if abs(bb[0]) <= 180.0 and abs(bb[2]) <= 180.0 and abs(bb[1]) <= 90.0 and abs(bb[3]) <= 90.0:
                self.is_wgs84 = True
            self.items.append((bb, geom, feat.get("properties") or {}))

    def query(self, ux: float, uy: float, lon: float, lat: float) -> Optional[Dict[str, Any]]:
        if not self.items:
            return None
        px, py = (lon, lat) if self.is_wgs84 else (ux, uy)
        for bb, geom, props in self.items:
            if bb[0] <= px <= bb[2] and bb[1] <= py <= bb[3]:
                if _point_in_geom(px, py, geom):
                    return props
        return None


# ---------------------------------------------------------------------------
# Exact statistics (Mann-Whitney ROC-AUC, bootstrap CI, enrichment)
# ---------------------------------------------------------------------------

def _roc_auc_arrays(pos: np.ndarray, neg: np.ndarray) -> float:
    """Exact Mann-Whitney U ROC-AUC with 0.5 credit for ties (rank-based, O((N+M) log(N+M)))."""
    n_pos = len(pos)
    n_neg = len(neg)
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    scores = np.concatenate([pos, neg]).astype(np.float64)
    order = np.argsort(scores, kind="mergesort")
    sorted_scores = scores[order]
    n_total = len(scores)

    # Compute average ranks (1-based) for tied values
    ranks = np.empty(n_total, dtype=np.float64)
    i = 0
    while i < n_total:
        j = i + 1
        while j < n_total and sorted_scores[j] == sorted_scores[i]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        ranks[i:j] = avg_rank
        i = j

    inv_ranks = np.empty(n_total, dtype=np.float64)
    inv_ranks[order] = ranks
    rank_sum_pos = float(np.sum(inv_ranks[:n_pos]))
    u_stat = rank_sum_pos - (n_pos * (n_pos + 1)) / 2.0
    return float(u_stat / (n_pos * n_neg))


def _bootstrap_auc_pooled(
    pos: np.ndarray,
    neg: np.ndarray,
    rng: np.random.Generator,
    n_boot: int = N_BOOT,
) -> Optional[Tuple[float, float]]:
    if len(pos) < 2 or len(neg) < 2:
        return None
    # Precompute per-positive exact win fraction against neg (fast exact vectorization!)
    # Since AUC = mean_i [ P(pos_i > neg) + 0.5 P(pos_i == neg) ],
    # resampling positives with replacement equals resampling those win fractions!
    neg_sorted = np.sort(neg)
    left = np.searchsorted(neg_sorted, pos, side="left")
    right = np.searchsorted(neg_sorted, pos, side="right")
    wins = (left + 0.5 * (right - left)) / float(len(neg_sorted))
    idx = rng.integers(0, len(wins), size=(n_boot, len(wins)))
    boot_aucs = wins[idx].mean(axis=1)
    lo, hi = np.percentile(boot_aucs, [2.5, 97.5])
    return (round(float(lo), 4), round(float(hi), 4))


def _zone_matched_auc_and_ci(
    pos_by_zone: Dict[str, np.ndarray],
    neg_by_zone: Dict[str, np.ndarray],
    rng: np.random.Generator,
    n_boot: int = N_BOOT,
) -> Tuple[float, Optional[Tuple[float, float]]]:
    """Stratified (zone-matched) ROC-AUC: weighted average of within-zone Mann-Whitney U.

    Each positive is scored strictly against background points from its OWN zone,
    eliminating inter-zone observer-density confounding.
    """
    win_list: List[np.ndarray] = []
    for zid, pos in pos_by_zone.items():
        neg = neg_by_zone.get(zid)
        if pos is None or len(pos) == 0 or neg is None or len(neg) == 0:
            continue
        neg_sorted = np.sort(neg)
        left = np.searchsorted(neg_sorted, pos, side="left")
        right = np.searchsorted(neg_sorted, pos, side="right")
        wins = (left + 0.5 * (right - left)) / float(len(neg_sorted))
        win_list.append(wins)
    if not win_list:
        return float("nan"), None
    all_wins = np.concatenate(win_list)
    point_est = float(np.mean(all_wins))
    if len(all_wins) < 2:
        return point_est, None
    # Stratified bootstrap within each zone (falls back to pooled win resampling if zones are singletons)
    boot_means = np.zeros(n_boot, dtype=np.float64)
    total_n = float(len(all_wins))
    for w in win_list:
        k = len(w)
        idx = rng.integers(0, k, size=(n_boot, k))
        boot_means += w[idx].sum(axis=1)
    boot_means /= total_n
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return point_est, (round(float(lo), 4), round(float(hi), 4))


def _safe_round(val: float, ndigits: int = 4) -> Optional[float]:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    return round(float(val), ndigits)


def _cell_from_utm(grid: GridSpec, ux: float, uy: float) -> Tuple[int, int]:
    """Exact grid cell containment (pixel c covers [min_x + c*res, min_x + (c+1)*res))."""
    c = int(math.floor((ux - grid.min_x) / grid.resolution_m))
    r = int(math.floor((grid.max_y - uy) / grid.resolution_m))
    return r, c


def _in_grid(grid: GridSpec, r: int, c: int) -> bool:
    return 0 <= r < grid.height and 0 <= c < grid.width


def _compute_metrics_block(
    pos_rows: List[Dict[str, Any]],
    bg_pools: Dict[str, Dict[str, Dict[str, np.ndarray]]],
    score_key: str,
    score_3x3_key: str,
    bg_pool_names: Sequence[str],
    rng: np.random.Generator,
    extra_open_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute exact single-pixel and symmetric 3x3 metrics for one presence subset."""
    n_pos = len(pos_rows)
    if n_pos == 0:
        return {"n_pos": 0, "n_unique_pixels": 0}

    unique_pixels = len({(p["zone_id"], p["row"], p["col"]) for p in pos_rows})
    zones_present = sorted({p["zone_id"] for p in pos_rows})

    pos_scores = np.array([float(p[score_key]) for p in pos_rows], dtype=np.float64)
    pos_scores_3x3 = np.array([float(p[score_3x3_key]) for p in pos_rows], dtype=np.float64)
    pos_by_zone: Dict[str, np.ndarray] = {}
    pos_3x3_by_zone: Dict[str, np.ndarray] = {}
    for zid in zones_present:
        pos_by_zone[zid] = np.array(
            [float(p[score_key]) for p in pos_rows if p["zone_id"] == zid], dtype=np.float64
        )
        pos_3x3_by_zone[zid] = np.array(
            [float(p[score_3x3_key]) for p in pos_rows if p["zone_id"] == zid], dtype=np.float64
        )

    pos_active_pct = 100.0 * float(np.mean(pos_scores > 0.0))
    pos_active_3x3_pct = 100.0 * float(np.mean(pos_scores_3x3 > 0.0))

    # Build zone-matched uniform background summary (weighted by n_pos_z)
    zm_bg_means = []
    zm_bg_actives = []
    zm_bg_actives_3x3 = []
    zm_bg_open = []
    top30_hits_ge = 0
    top30_hits_gt = 0
    top10_hits_ge = 0
    top10_hits_gt = 0
    for zid in zones_present:
        p_z = pos_by_zone[zid]
        b_z = bg_pools["uniform"][zid][score_key]
        b_z_3x3 = bg_pools["uniform"][zid][score_3x3_key]
        w = len(p_z)
        zm_bg_means.append(w * float(np.mean(b_z)))
        zm_bg_actives.append(w * 100.0 * float(np.mean(b_z > 0.0)))
        zm_bg_actives_3x3.append(w * 100.0 * float(np.mean(b_z_3x3 > 0.0)))
        if extra_open_key is not None:
            b_open_z = bg_pools["uniform"][zid][extra_open_key]
            zm_bg_open.append(w * 100.0 * float(np.mean(b_open_z > 0.0)))
        p70 = float(np.percentile(b_z, 70))
        p90 = float(np.percentile(b_z, 90))
        top30_hits_ge += int(np.sum(p_z >= p70))
        top30_hits_gt += int(np.sum(p_z > p70))
        top10_hits_ge += int(np.sum(p_z >= p90))
        top10_hits_gt += int(np.sum(p_z > p90))

    zm_bg_mean = sum(zm_bg_means) / float(n_pos)
    zm_bg_active_pct = sum(zm_bg_actives) / float(n_pos)
    zm_bg_active_3x3_pct = sum(zm_bg_actives_3x3) / float(n_pos)

    out: Dict[str, Any] = {
        "n_pos": n_pos,
        "n_unique_pixels": unique_pixels,
        "zones_represented": zones_present,
        "small_n_warning": bool(n_pos < 20 or unique_pixels < 15),
        "pos_mean_pct": round(100.0 * float(np.mean(pos_scores)), 2),
        "pos_median_pct": round(100.0 * float(np.median(pos_scores)), 2),
        "bg_uniform_zone_matched_mean_pct": round(100.0 * zm_bg_mean, 2),
        "lift_vs_uniform_zone_matched_pct_pts": round(100.0 * (float(np.mean(pos_scores)) - zm_bg_mean), 2),
        "pos_active_gt0_pct": round(pos_active_pct, 2),
        "bg_uniform_zone_matched_active_gt0_pct": round(zm_bg_active_pct, 2),
        "active_enrichment_ratio": _safe_round(
            pos_active_pct / zm_bg_active_pct if zm_bg_active_pct > 0 else float("nan"), 2
        ),
        "pos_active_3x3_gt0_pct": round(pos_active_3x3_pct, 2),
        "bg_uniform_zone_matched_active_3x3_gt0_pct": round(zm_bg_active_3x3_pct, 2),
        "active_3x3_enrichment_ratio": _safe_round(
            pos_active_3x3_pct / zm_bg_active_3x3_pct if zm_bg_active_3x3_pct > 0 else float("nan"), 2
        ),
        "hit_rate_ge_bg_p70_pct": round(100.0 * top30_hits_ge / float(n_pos), 2),
        "hit_rate_gt_bg_p70_pct": round(100.0 * top30_hits_gt / float(n_pos), 2),
        "hit_rate_ge_bg_p90_pct": round(100.0 * top10_hits_ge / float(n_pos), 2),
        "hit_rate_gt_bg_p90_pct": round(100.0 * top10_hits_gt / float(n_pos), 2),
        "controls": {},
    }

    if extra_open_key is not None:
        pos_open_pct = 100.0 * float(np.mean([float(p[extra_open_key]) > 0.0 for p in pos_rows]))
        zm_bg_open_pct = sum(zm_bg_open) / float(n_pos)
        out["pos_open_habitat_gt0_pct"] = round(pos_open_pct, 2)
        out["bg_uniform_zone_matched_open_habitat_gt0_pct"] = round(zm_bg_open_pct, 2)
        out["open_habitat_enrichment_ratio"] = _safe_round(
            pos_open_pct / zm_bg_open_pct if zm_bg_open_pct > 0 else float("nan"), 2
        )

    def _pos_in_pool(row: Dict[str, Any], pool_name: str) -> bool:
        if pool_name == "uniform":
            return True
        if pool_name == "forest":
            return int(row["host_id"]) > 0
        if pool_name == "pine":
            return int(row["host_id"]) == 1
        if pool_name == "treeless":
            return int(row["host_id"]) == 0
        if pool_name == "open_habitat":
            return int(row["open_habitat_id"]) > 0
        return True

    for pool_name in bg_pool_names:
        cond_rows = [p for p in pos_rows if _pos_in_pool(p, pool_name)]
        cond_zones = sorted({p["zone_id"] for p in cond_rows})
        cond_scores = np.array([float(p[score_key]) for p in cond_rows], dtype=np.float64)
        cond_scores_3x3 = np.array([float(p[score_3x3_key]) for p in cond_rows], dtype=np.float64)
        cond_by_zone: Dict[str, np.ndarray] = {}
        cond_3x3_by_zone: Dict[str, np.ndarray] = {}
        for zid in cond_zones:
            cond_by_zone[zid] = np.array(
                [float(p[score_key]) for p in cond_rows if p["zone_id"] == zid], dtype=np.float64
            )
            cond_3x3_by_zone[zid] = np.array(
                [float(p[score_3x3_key]) for p in cond_rows if p["zone_id"] == zid], dtype=np.float64
            )

        neg_by_zone = {
            zid: bg_pools[pool_name][zid][score_key]
            for zid in bg_pools[pool_name]
            if len(bg_pools[pool_name][zid][score_key]) > 0
        }
        neg_3x3_by_zone = {
            zid: bg_pools[pool_name][zid][score_3x3_key]
            for zid in bg_pools[pool_name]
            if len(bg_pools[pool_name][zid][score_3x3_key]) > 0
        }
        # Zone-matched conditional ROC-AUC (presences & background matched to BOTH zone and domain!)
        zm_auc, zm_ci = _zone_matched_auc_and_ci(cond_by_zone, neg_by_zone, rng)
        zm_auc_3x3, zm_ci_3x3 = _zone_matched_auc_and_ci(cond_3x3_by_zone, neg_3x3_by_zone, rng)

        # Pooled across all 8 zones (global)
        all_bg_list = [neg_by_zone[z] for z in sorted(neg_by_zone)]
        all_bg = np.concatenate(all_bg_list) if all_bg_list else np.array([], dtype=np.float64)
        pooled_all_auc = _roc_auc_arrays(cond_scores, all_bg)
        pooled_all_ci = _bootstrap_auc_pooled(cond_scores, all_bg, rng)

        # Pooled restricted to zones that have >= 1 conditional positive
        occ_bg_list = [neg_by_zone[z] for z in cond_zones if z in neg_by_zone]
        occ_bg = np.concatenate(occ_bg_list) if occ_bg_list else np.array([], dtype=np.float64)
        pooled_occ_auc = _roc_auc_arrays(cond_scores, occ_bg)

        # Symmetric 3x3 pooled across occupied zones
        occ_bg_3x3_list = [neg_3x3_by_zone[z] for z in cond_zones if z in neg_3x3_by_zone]
        occ_bg_3x3 = np.concatenate(occ_bg_3x3_list) if occ_bg_3x3_list else np.array([], dtype=np.float64)
        pooled_occ_3x3_auc = _roc_auc_arrays(cond_scores_3x3, occ_bg_3x3)

        out["controls"][pool_name] = {
            "domain_matched_control": pool_name != "uniform",
            "n_pos_in_domain": int(len(cond_rows)),
            "n_bg_all_zones": int(len(all_bg)),
            "n_bg_occupied_zones": int(len(occ_bg)),
            "roc_auc_zone_matched": _safe_round(zm_auc, 4),
            "roc_auc_zone_matched_ci95": list(zm_ci) if zm_ci else None,
            "roc_auc_pooled_all_8_zones": _safe_round(pooled_all_auc, 4),
            "roc_auc_pooled_all_8_zones_ci95": list(pooled_all_ci) if pooled_all_ci else None,
            "roc_auc_pooled_occupied_zones": _safe_round(pooled_occ_auc, 4),
            "symmetric_3x3_roc_auc_zone_matched": _safe_round(zm_auc_3x3, 4),
            "symmetric_3x3_roc_auc_zone_matched_ci95": list(zm_ci_3x3) if zm_ci_3x3 else None,
            "symmetric_3x3_roc_auc_pooled_occupied_zones": _safe_round(pooled_occ_3x3_auc, 4),
        }

    return out


# ---------------------------------------------------------------------------
# Forensic miss classification helpers
# ---------------------------------------------------------------------------

def _classify_cardo_pixel(
    rec: Dict[str, Any],
    mfe_props: Optional[Dict[str, Any]],
    idem_props: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Classify exactly why a cardo / host_cardo pixel scored >0 or ==0."""
    open_id = int(rec["open_habitat_id"])
    open_prefire = int(rec["open_habitat_id_prefire"])
    fire_year = int(rec["fire_year"])
    host_id = int(rec["host_id"])
    fcc = float(rec["fcc_pct"])
    dem = float(rec["dem"])
    slope = float(rec["slope_deg"])
    ph = float(rec["soil_ph"])
    sand = float(rec["soil_sand_pct"])
    static = float(rec["cardo_static"])
    dist_open_m = float(rec["dist_to_open_habitat_m"])

    # Determine MFE/IDEM raw context AND exact mapper outputs
    mfe_summary = None
    mfe_mapped_id: Optional[int] = None
    if mfe_props:
        mfe_mapped_id = int(map_mfe_ff_uso_to_open_habitat(mfe_props))
        mfe_summary = {
            "mapped_open_id": mfe_mapped_id,
            "id_claifn": mfe_props.get("id_claifn"),
            "nb_claifin": mfe_props.get("nb_claifin"),
            "nb_tipestr": mfe_props.get("nb_tipestr"),
            "descr_clamfe": mfe_props.get("descr_clamfe"),
            "nb_forher": mfe_props.get("nb_forher"),
            "nb_format": mfe_props.get("nb_format"),
            "nm_fccarb": mfe_props.get("nm_fccarb"),
            "nb_lulucf_nivel1": mfe_props.get("nb_lulucf_nivel1"),
        }
    idem_summary = None
    idem_mapped_id: Optional[int] = None
    if idem_props:
        idem_mapped_id = int(map_idem_mtforest_to_open_habitat(idem_props))
        # Keep only concise descriptive keys from IDEM
        idem_summary = {"mapped_open_id": idem_mapped_id}
        for k in (
            "DS_CLAIFN",
            "CD_CLAIFN",
            "DS_USOSSUE",
            "DS_FORHER",
            "DS_FORMAT",
            "DS_FORMAT2",
            "NM_FCC_L24",
            "NM_FCC_L16",
            "DS_SP1",
        ):
            if k in idem_props and idem_props.get(k) not in (None, ""):
                idem_summary[k] = idem_props.get(k)

    # Check if pixel hit active habitat
    if open_id > 0 and static > 0.0:
        limiting_comp = min(
            (
                ("host", rec["cardo_host_score"]),
                ("elev", rec["cardo_elev_score"]),
                ("slope", rec["cardo_slope_score"]),
                ("fcc", rec["cardo_fcc_score"]),
                ("ph", rec["cardo_ph_score"]),
                ("twi", rec["cardo_twi_score"]),
                ("aspect", rec["cardo_aspect_score"]),
            ),
            key=lambda kv: kv[1],
        )[0]
        return {
            "status": "active_hit",
            "primary_cause": "active_cardo_habitat",
            "limiting_component": limiting_comp,
            "mfe_raw_polygon": mfe_summary,
            "idem_raw_polygon": idem_summary,
        }

    # Case B: open_habitat_id > 0, but suitability.py hard-zeroed it!
    if open_id > 0 and static == 0.0:
        failed_gates: List[str] = []
        if rec["cardo_ph_score"] <= 0.01:
            # Below opt_low (6.2) is acidic ramp; above opt_high (8.0) is alkaline ramp
            failed_gates.append("ph_too_acidic" if ph < 6.2 else "ph_too_alkaline")
        if rec["cardo_elev_score"] <= 0.01:
            failed_gates.append("elev_too_high" if dem > 1250.0 else "elev_too_low")
        if rec["cardo_slope_score"] <= 0.01:
            failed_gates.append("slope_too_steep")
        if rec["cardo_fcc_score"] <= 0.01:
            failed_gates.append("fcc_too_dense")
        if not failed_gates:
            failed_gates.append("other_gate")
        return {
            "status": "open_habitat_but_static_zero",
            "primary_cause": "+".join(failed_gates),
            "failed_gates": failed_gates,
            "mfe_raw_polygon": mfe_summary,
            "idem_raw_polygon": idem_summary,
        }

    # Case A: open_habitat_id == 0 (excluded by landcover.npz or fire)
    if open_prefire > 0 and fire_year > 0:
        cause = "burnt_2025_2026_post_sighting"
    elif abs(ph - 6.80) < 0.02 and sand < 1.0:
        cause = "water_reservoir_or_shore"
    elif mfe_mapped_id is not None and mfe_mapped_id > 0:
        # MFE ff_uso mapper ACTUALLY assigned open_habitat > 0, then a downstream step zeroed it!
        reasons: List[str] = []
        if rec["forest_official"] == 0 and idem_mapped_id == 0:
            reasons.append("idem_override_to_0")
        if fcc >= 35.0:
            reasons.append("fcc_ge_35")
        if host_id in (1, 4, 6):
            reasons.append(f"non_dehesa_host_{HOST_CODES.get(host_id, host_id)}")
        if not reasons:
            reasons.append("raster_edge_or_other")
        cause = "mfe_open_gt0_killed_by_" + "+".join(reasons)
    elif mfe_mapped_id == 0:
        # MFE polygon was in the queried subset (121/141/142/171 or 111@FCC<35), but MFE mapper returned 0!
        if idem_mapped_id is not None and idem_mapped_id > 0:
            reasons = []
            if fcc >= 35.0:
                reasons.append("fcc_ge_35")
            if host_id in (1, 4, 6):
                reasons.append(f"non_dehesa_host_{HOST_CODES.get(host_id, host_id)}")
            cause = "idem_open_gt0_killed_by_" + ("+".join(reasons) if reasons else "other")
        elif host_id > 0 and fcc >= 35.0:
            cause = "closed_forest_canopy_or_dense_woodland"
        else:
            cla = mfe_props.get("id_claifn") if mfe_props else None
            cause = f"mfe_mapper_returned_0_claifn_{cla}"
    elif host_id > 0 and fcc >= 35.0:
        cause = "closed_forest_canopy"
    elif host_id > 0 and fcc < 35.0:
        cause = f"wooded_low_fcc_host_{HOST_CODES.get(host_id, host_id)}"
    elif dem > 1500.0:
        cause = "treeless_high_alpine_rock_or_scrub_mfe_absent"
    else:
        # host_id == 0, no MFE open polygon (121/141/142/171/111@FCC<35), dem <= 1500:
        # agricultural fallow/crops (id_claifn=200), urban/roadside (300), wetland (143), bare rock (151/152)
        cause = "treeless_mfe_omitted_ag_urban_road_or_rock"

    near_tag = (
        "adjacent_1_pixel_le75m"
        if dist_open_m <= 75.0
        else ("near_le150m" if dist_open_m <= 150.0 else ("near_le250m" if dist_open_m <= 250.0 else "far_gt250m"))
    )
    return {
        "status": "open_habitat_zero",
        "primary_cause": cause,
        "proximity_to_open_habitat": near_tag,
        "mfe_raw_polygon": mfe_summary,
        "idem_raw_polygon": idem_summary,
    }


def _classify_niscalo_pixel(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Classify why a niscalo pixel scored >0 or ==0."""
    static = float(rec["niscalo_static"])
    prefire = float(rec["niscalo_static_prefire"])
    fire_year = int(rec["fire_year"])
    host_id = int(rec["host_id"])
    dem = float(rec["dem"])
    slope = float(rec["slope_deg"])
    ph = float(rec["soil_ph"])
    dist_pine_m = float(rec["dist_to_pine_m"])

    if static > 0.0:
        return {"status": "active_hit", "primary_cause": "active_pine_habitat"}

    if prefire > 0.0 and fire_year > 0:
        return {"status": "static_zero", "primary_cause": "burnt_2025_2026_post_sighting"}

    if host_id != 1:
        near_tag = (
            "adjacent_1_pixel_le75m"
            if dist_pine_m <= 75.0
            else ("near_le150m" if dist_pine_m <= 150.0 else ("near_le250m" if dist_pine_m <= 250.0 else "far_gt250m"))
        )
        return {
            "status": "static_zero",
            "primary_cause": f"non_pine_host_{HOST_CODES.get(host_id, host_id)}",
            "proximity_to_pine": near_tag,
        }

    # host_id == 1 (pine!), killed by an environmental hard gate
    failed_gates: List[str] = []
    if rec["niscalo_elev_score"] <= 0.01:
        failed_gates.append("elev_too_high" if dem > 1650.0 else "elev_too_low")
    if rec["niscalo_slope_score"] <= 0.01:
        failed_gates.append("slope_too_steep")
    if rec["niscalo_ph_score"] <= 0.01:
        failed_gates.append("ph_too_acidic" if ph < 4.8 else "ph_too_alkaline")
    if not failed_gates:
        failed_gates.append("other_gate")
    return {
        "status": "static_zero",
        "primary_cause": "pine_but_" + "+".join(failed_gates),
        "failed_gates": failed_gates,
    }


def _dedupe_unique_pixels(rows: List[Dict[str, Any]], score_key: str) -> List[Dict[str, Any]]:
    """Collapse multiple sightings on the same 50 m pixel to one representative row (deterministic by gbif_id)."""
    by_pix: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
    for row in sorted(rows, key=lambda x: str(x.get("gbif_id", ""))):
        key = (row["zone_id"], int(row["row"]), int(row["col"]))
        if key not in by_pix:
            by_pix[key] = row
    return list(by_pix.values())


# ---------------------------------------------------------------------------
# Main benchmark pipeline
# ---------------------------------------------------------------------------

def main() -> None:
    if not EVAL_ALL_PATH.exists():
        raise SystemExit(f"No encontrado {EVAL_ALL_PATH}")

    raw_eval = json.loads(EVAL_ALL_PATH.read_text(encoding="utf-8"))
    records: List[Dict[str, Any]] = raw_eval["records"] if isinstance(raw_eval, dict) else raw_eval
    open_records_count = len(json.loads(OPEN_PATH.read_text(encoding="utf-8"))) if OPEN_PATH.exists() else 0

    zones_cfg = load_zones_config()
    profiles = load_species_profiles()
    prof_niscalo = profiles["niscalo"]
    prof_cardo = profiles["cardo"]
    open_weights = {int(k): float(v) for k, v in (prof_cardo.get("open_habitat_weights") or {1: 1.0, 2: 0.78, 3: 0.55, 4: 0.30}).items()}

    rng = np.random.default_rng(SEED)

    zone_stacks: Dict[str, Dict[str, Any]] = {}
    bg_pools: Dict[str, Dict[str, Dict[str, np.ndarray]]] = {
        "uniform": {},
        "forest": {},
        "pine": {},
        "treeless": {},
        "open_habitat": {},
    }
    zone_inventory: Dict[str, Dict[str, Any]] = {}

    print("Loading 8 active zones, computing static habitat (live + pre-fire), and sampling backgrounds...")
    for zid in zones_cfg:
        zdir = DATA_DIR / "zones" / zid
        grid, layers = load_raster_stack(zdir, official_legal=True, fires=True, forest=True)
        _, layers_pf = load_raster_stack(zdir, official_legal=True, fires=False, forest=True)

        nis_live = compute_static_habitat(layers, prof_niscalo, season_solar_key="solar_mid_autumn")
        nis_pf = compute_static_habitat(layers_pf, prof_niscalo, season_solar_key="solar_mid_autumn")
        car_live = compute_static_habitat(layers, prof_cardo, season_solar_key="solar_mid_autumn")
        car_pf = compute_static_habitat(layers_pf, prof_cardo, season_solar_key="solar_mid_autumn")

        host_id = np.rint(layers["host_id"]).astype(np.int16)
        open_id = np.rint(layers.get("open_habitat_id", np.zeros_like(layers["dem"]))).astype(np.int16)
        open_id_pf = np.rint(layers_pf.get("open_habitat_id", np.zeros_like(layers["dem"]))).astype(np.int16)

        open_weight_map = np.zeros_like(layers["dem"], dtype=np.float32)
        for code, w in open_weights.items():
            open_weight_map[open_id == code] = w
        open_weight_map_pf = np.zeros_like(layers["dem"], dtype=np.float32)
        for code, w in open_weights.items():
            open_weight_map_pf[open_id_pf == code] = w

        # Symmetric 3x3 max layers (150 m x 150 m) applied identically to presences and backgrounds
        nis_live_3x3 = maximum_filter(nis_live["static_habitat"], size=3)
        nis_pf_3x3 = maximum_filter(nis_pf["static_habitat"], size=3)
        car_live_3x3 = maximum_filter(car_live["static_habitat"], size=3)
        car_pf_3x3 = maximum_filter(car_pf["static_habitat"], size=3)
        open_w_3x3 = maximum_filter(open_weight_map, size=3)
        open_w_pf_3x3 = maximum_filter(open_weight_map_pf, size=3)
        open_id_3x3 = maximum_filter(open_id, size=3)
        open_id_5x5 = maximum_filter(open_id, size=5)

        # Exact Euclidean distance (m) to nearest open_habitat_id > 0, cardo_static > 0, pine host_id == 1
        res_m = float(grid.resolution_m)
        dist_open_m = (
            distance_transform_edt(open_id == 0) * res_m
            if np.any(open_id > 0)
            else np.full(open_id.shape, 99999.0, dtype=np.float32)
        )
        dist_cardo_m = (
            distance_transform_edt(car_live["static_habitat"] <= 0.0) * res_m
            if np.any(car_live["static_habitat"] > 0.0)
            else np.full(open_id.shape, 99999.0, dtype=np.float32)
        )
        dist_pine_m = (
            distance_transform_edt(host_id != 1) * res_m
            if np.any(host_id == 1)
            else np.full(host_id.shape, 99999.0, dtype=np.float32)
        )

        zone_stacks[zid] = {
            "grid": grid,
            "layers": layers,
            "layers_pf": layers_pf,
            "host_id": host_id,
            "open_id": open_id,
            "open_id_pf": open_id_pf,
            "open_weight": open_weight_map,
            "open_weight_pf": open_weight_map_pf,
            "nis_live": nis_live,
            "nis_pf": nis_pf,
            "car_live": car_live,
            "car_pf": car_pf,
            "nis_live_3x3": nis_live_3x3,
            "nis_pf_3x3": nis_pf_3x3,
            "car_live_3x3": car_live_3x3,
            "car_pf_3x3": car_pf_3x3,
            "open_w_3x3": open_w_3x3,
            "open_w_pf_3x3": open_w_pf_3x3,
            "open_id_3x3": open_id_3x3,
            "open_id_5x5": open_id_5x5,
            "dist_open_m": dist_open_m.astype(np.float32),
            "dist_cardo_m": dist_cardo_m.astype(np.float32),
            "dist_pine_m": dist_pine_m.astype(np.float32),
        }

        # Sample background pools for this zone
        h, w = grid.height, grid.width
        n_cells = h * w

        def _extract_bg(flat_idx: np.ndarray) -> Dict[str, np.ndarray]:
            rr = flat_idx // w
            cc = flat_idx % w
            return {
                "niscalo_static": nis_live["static_habitat"][rr, cc].astype(np.float64),
                "niscalo_static_3x3": nis_live_3x3[rr, cc].astype(np.float64),
                "niscalo_static_prefire": nis_pf["static_habitat"][rr, cc].astype(np.float64),
                "niscalo_static_prefire_3x3": nis_pf_3x3[rr, cc].astype(np.float64),
                "cardo_static": car_live["static_habitat"][rr, cc].astype(np.float64),
                "cardo_static_3x3": car_live_3x3[rr, cc].astype(np.float64),
                "cardo_static_prefire": car_pf["static_habitat"][rr, cc].astype(np.float64),
                "cardo_static_prefire_3x3": car_pf_3x3[rr, cc].astype(np.float64),
                "open_weight": open_weight_map[rr, cc].astype(np.float64),
                "open_weight_3x3": open_w_3x3[rr, cc].astype(np.float64),
                "open_weight_prefire": open_weight_map_pf[rr, cc].astype(np.float64),
                "open_weight_prefire_3x3": open_w_pf_3x3[rr, cc].astype(np.float64),
                "open_habitat_id": open_id[rr, cc].astype(np.float64),
            }

        def _sample_mask(mask: np.ndarray, k: int) -> Dict[str, np.ndarray]:
            idx = np.flatnonzero(mask.ravel())
            if len(idx) == 0:
                return _extract_bg(np.array([], dtype=np.int64))
            take = min(k, len(idx))
            chosen = rng.choice(idx, size=take, replace=False)
            return _extract_bg(chosen)

        uniform_idx = rng.choice(n_cells, size=min(BG_PER_ZONE, n_cells), replace=False)
        bg_pools["uniform"][zid] = _extract_bg(uniform_idx)
        bg_pools["forest"][zid] = _sample_mask(host_id > 0, BG_PER_ZONE)
        bg_pools["pine"][zid] = _sample_mask(host_id == 1, BG_PER_ZONE)
        bg_pools["treeless"][zid] = _sample_mask(host_id == 0, BG_PER_ZONE)
        bg_pools["open_habitat"][zid] = _sample_mask(open_id > 0, BG_PER_ZONE)

        ha = (res_m * res_m) / 1e4
        zone_inventory[zid] = {
            "name": zones_cfg[zid].name,
            "region": zones_cfg[zid].region,
            "grid_shape": [h, w],
            "area_ha": round(n_cells * ha, 1),
            "pine_host_pct": round(100.0 * float(np.mean(host_id == 1)), 2),
            "niscalo_active_pct": round(100.0 * float(np.mean(nis_live["static_habitat"] > 0.0)), 2),
            "niscalo_mean_pct": round(100.0 * float(np.mean(nis_live["static_habitat"])), 2),
            "treeless_host0_pct": round(100.0 * float(np.mean(host_id == 0)), 2),
            "open_habitat_pct": round(100.0 * float(np.mean(open_id > 0)), 2),
            "cardo_active_pct": round(100.0 * float(np.mean(car_live["static_habitat"] > 0.0)), 2),
            "cardo_mean_pct": round(100.0 * float(np.mean(car_live["static_habitat"])), 2),
            "open_habitat_but_cardo_zero_pct_of_open": round(
                100.0 * float(np.mean(car_live["static_habitat"][open_id > 0] <= 0.0)), 2
            )
            if np.any(open_id > 0)
            else 0.0,
            "bg_counts": {k: int(len(bg_pools[k][zid]["cardo_static"])) for k in bg_pools},
        }
        print(
            f"  {zid:18s} pine={zone_inventory[zid]['pine_host_pct']:5.1f}% "
            f"niscalo>0={zone_inventory[zid]['niscalo_active_pct']:5.1f}% | "
            f"open>0={zone_inventory[zid]['open_habitat_pct']:5.1f}% "
            f"cardo>0={zone_inventory[zid]['cardo_active_pct']:5.1f}% "
            f"(open_killed_by_gates={zone_inventory[zid]['open_habitat_but_cardo_zero_pct_of_open']:4.1f}%)"
        )

    # -----------------------------------------------------------------------
    # Match GBIF records to exact zone grids (disjoint primary zone assignment)
    # -----------------------------------------------------------------------
    evaluated_by_group: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    overlap_count = 0
    outside_grid_count = 0

    for rec in records:
        grp = str(rec.get("group") or "")
        if grp not in ("niscalo", "cardo", "host_cardo"):
            continue
        lat = rec.get("lat")
        lon = rec.get("lon")
        if lat is None or lon is None:
            continue
        lat_f, lon_f = float(lat), float(lon)
        ux_arr, uy_arr = wgs84_to_utm30n(lon_f, lat_f)
        ux, uy = float(ux_arr), float(uy_arr)

        hits: List[Tuple[str, int, int, float]] = []
        for zid, st in zone_stacks.items():
            grid = st["grid"]
            r, c = _cell_from_utm(grid, ux, uy)
            if _in_grid(grid, r, c):
                cx = grid.min_x + 0.5 * grid.width * grid.resolution_m
                cy = grid.max_y - 0.5 * grid.height * grid.resolution_m
                dist_center = math.hypot(ux - cx, uy - cy)
                hits.append((zid, r, c, dist_center))

        if not hits:
            if rec.get("zone_id") in zone_stacks:
                outside_grid_count += 1
            continue

        if len(hits) > 1:
            overlap_count += 1

        # Prefer pre-assigned zone_id if it contains the point; else nearest zone center
        pref_zid = rec.get("zone_id")
        chosen = None
        for item in hits:
            if item[0] == pref_zid:
                chosen = item
                break
        if chosen is None:
            chosen = min(hits, key=lambda x: x[3])

        zid, r, c, _ = chosen
        st = zone_stacks[zid]
        layers = st["layers"]
        nis = st["nis_live"]
        car = st["car_live"]

        fire_yr = int(round(float(layers["fire_year"][r, c]))) if "fire_year" in layers else 0
        forest_off = int(round(float(layers["forest_official"][r, c]))) if "forest_official" in layers else -1
        legal_st = int(round(float(layers["legal_status"][r, c]))) if "legal_status" in layers else -1
        tree_sp = int(round(float(layers["tree_species"][r, c]))) if "tree_species" in layers else 0
        sand_pct = float(layers["soil_sand_pct"][r, c]) if "soil_sand_pct" in layers else float("nan")

        row_data: Dict[str, Any] = {
            "gbif_id": rec.get("gbif_id"),
            "group": grp,
            "scientific_name": rec.get("scientific_name"),
            "zone_id": zid,
            "row": r,
            "col": c,
            "lat": round(lat_f, 6),
            "lon": round(lon_f, 6),
            "ux": round(ux, 1),
            "uy": round(uy, 1),
            "year": rec.get("year"),
            "month": rec.get("month"),
            "season": rec.get("season"),
            "uncertainty_m": rec.get("uncertainty_m"),
            "spatial_250m": bool(rec.get("spatial_250m")),
            "license": rec.get("license"),
            "is_open_commercial": bool(rec.get("is_open_commercial")),
            "is_inaturalist": bool(rec.get("is_inaturalist")),
            "locality": rec.get("locality"),
            # Raster features
            "host_id": int(st["host_id"][r, c]),
            "host_code": HOST_CODES.get(int(st["host_id"][r, c]), "unknown"),
            "tree_species": tree_sp,
            "open_habitat_id": int(st["open_id"][r, c]),
            "open_habitat_code": OPEN_HABITAT_CODES.get(int(st["open_id"][r, c]), "unknown"),
            "open_habitat_id_prefire": int(st["open_id_pf"][r, c]),
            "open_habitat_3x3_max": int(st["open_id_3x3"][r, c]),
            "open_habitat_5x5_max": int(st["open_id_5x5"][r, c]),
            "dist_to_open_habitat_m": round(float(st["dist_open_m"][r, c]), 1),
            "dist_to_cardo_static_m": round(float(st["dist_cardo_m"][r, c]), 1),
            "dist_to_pine_m": round(float(st["dist_pine_m"][r, c]), 1),
            "dem": round(float(layers["dem"][r, c]), 1),
            "slope_deg": round(float(layers["slope_deg"][r, c]), 2),
            "fcc_pct": round(float(layers["fcc_pct"][r, c]), 1),
            "soil_ph": round(float(layers["soil_ph"][r, c]), 2),
            "soil_sand_pct": round(sand_pct, 1) if not math.isnan(sand_pct) else None,
            "twi": round(float(layers["twi"][r, c]), 2),
            "northness": round(float(layers["northness"][r, c]), 3),
            "fire_year": fire_yr,
            "forest_official": forest_off,
            "legal_status": legal_st,
            # Scores (live & prefire, exact single-pixel & symmetric 3x3)
            "niscalo_static": float(nis["static_habitat"][r, c]),
            "niscalo_static_3x3": float(st["nis_live_3x3"][r, c]),
            "niscalo_static_prefire": float(st["nis_pf"]["static_habitat"][r, c]),
            "niscalo_static_prefire_3x3": float(st["nis_pf_3x3"][r, c]),
            "niscalo_host_score": round(float(nis["host_score"][r, c]), 4),
            "niscalo_elev_score": round(float(nis["elev_score"][r, c]), 4),
            "niscalo_slope_score": round(float(nis["slope_score"][r, c]), 4),
            "niscalo_fcc_score": round(float(nis["fcc_score"][r, c]), 4),
            "niscalo_ph_score": round(float(nis["ph_score"][r, c]), 4),
            "niscalo_twi_score": round(float(nis["twi_score"][r, c]), 4),
            "niscalo_aspect_score": round(float(nis["aspect_score"][r, c]), 4),
            "cardo_static": float(car["static_habitat"][r, c]),
            "cardo_static_3x3": float(st["car_live_3x3"][r, c]),
            "cardo_static_prefire": float(st["car_pf"]["static_habitat"][r, c]),
            "cardo_static_prefire_3x3": float(st["car_pf_3x3"][r, c]),
            "cardo_host_score": round(float(car["host_score"][r, c]), 4),
            "cardo_elev_score": round(float(car["elev_score"][r, c]), 4),
            "cardo_slope_score": round(float(car["slope_score"][r, c]), 4),
            "cardo_fcc_score": round(float(car["fcc_score"][r, c]), 4),
            "cardo_ph_score": round(float(car["ph_score"][r, c]), 4),
            "cardo_twi_score": round(float(car["twi_score"][r, c]), 4),
            "cardo_aspect_score": round(float(car["aspect_score"][r, c]), 4),
            "open_weight": float(st["open_weight"][r, c]),
            "open_weight_3x3": float(st["open_w_3x3"][r, c]),
            "open_weight_prefire": float(st["open_weight_pf"][r, c]),
            "open_weight_prefire_3x3": float(st["open_w_pf_3x3"][r, c]),
        }
        evaluated_by_group[grp].append(row_data)

    print(
        f"Matched GBIF citations inside 8 active zone grids: "
        f"niscalo={len(evaluated_by_group['niscalo'])}, "
        f"cardo={len(evaluated_by_group['cardo'])}, "
        f"host_cardo={len(evaluated_by_group['host_cardo'])} "
        f"(multi-zone bbox overlaps deduplicated: {overlap_count}, edge-outside-grid: {outside_grid_count})"
    )

    # -----------------------------------------------------------------------
    # Compute benchmark metrics per group and subset
    # -----------------------------------------------------------------------
    def _eval_group(
        grp: str,
        score_key: str,
        score_3x3_key: str,
        prefire_key: str,
        prefire_3x3_key: str,
        bg_pool_names: Sequence[str],
        extra_open_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        all_rows = evaluated_by_group[grp]
        subsets = {
            "eval_all": all_rows,
            "eval_all_spatial_250m": [x for x in all_rows if x["spatial_250m"]],
            "eval_all_unique_pixels": _dedupe_unique_pixels(all_rows, score_key),
            "open_commercial": [x for x in all_rows if x["is_open_commercial"]],
            "open_commercial_spatial_250m": [
                x for x in all_rows if x["is_open_commercial"] and x["spatial_250m"]
            ],
        }
        out_grp: Dict[str, Any] = {
            "live_fires_true": {},
            "prefire_fires_false_eval_all": _compute_metrics_block(
                all_rows,
                bg_pools,
                prefire_key,
                prefire_3x3_key,
                bg_pool_names,
                rng,
                extra_open_key=None,
            ),
            "by_zone_eval_all": {},
        }
        for sname, srows in subsets.items():
            out_grp["live_fires_true"][sname] = _compute_metrics_block(
                srows,
                bg_pools,
                score_key,
                score_3x3_key,
                bg_pool_names,
                rng,
                extra_open_key=extra_open_key,
            )

        for zid in zones_cfg:
            zrows = [x for x in all_rows if x["zone_id"] == zid]
            if not zrows:
                out_grp["by_zone_eval_all"][zid] = {"n_pos": 0}
                continue
            out_grp["by_zone_eval_all"][zid] = _compute_metrics_block(
                zrows,
                bg_pools,
                score_key,
                score_3x3_key,
                bg_pool_names,
                rng,
                extra_open_key=extra_open_key,
            )
        return out_grp

    benchmarks = {
        "niscalo_model_vs_niscalo_gbif": _eval_group(
            "niscalo",
            "niscalo_static",
            "niscalo_static_3x3",
            "niscalo_static_prefire",
            "niscalo_static_prefire_3x3",
            ("uniform", "forest", "pine"),
            extra_open_key=None,
        ),
        "cardo_model_vs_cardo_gbif": _eval_group(
            "cardo",
            "cardo_static",
            "cardo_static_3x3",
            "cardo_static_prefire",
            "cardo_static_prefire_3x3",
            ("uniform", "treeless", "open_habitat"),
            extra_open_key="open_habitat_id",
        ),
        "landcover_open_weight_vs_cardo_gbif": _eval_group(
            "cardo",
            "open_weight",
            "open_weight_3x3",
            "open_weight_prefire",
            "open_weight_prefire_3x3",
            ("uniform", "treeless"),
            extra_open_key="open_habitat_id",
        ),
        "cardo_model_vs_host_eryngium_gbif": _eval_group(
            "host_cardo",
            "cardo_static",
            "cardo_static_3x3",
            "cardo_static_prefire",
            "cardo_static_prefire_3x3",
            ("uniform", "treeless", "open_habitat"),
            extra_open_key="open_habitat_id",
        ),
        "landcover_open_weight_vs_host_eryngium_gbif": _eval_group(
            "host_cardo",
            "open_weight",
            "open_weight_3x3",
            "open_weight_prefire",
            "open_weight_prefire_3x3",
            ("uniform", "treeless"),
            extra_open_key="open_habitat_id",
        ),
    }

    # -----------------------------------------------------------------------
    # Forensic diagnosis of EVERY cardo & host_cardo miss (and niscalo miss)
    # -----------------------------------------------------------------------
    print("Loading cached MFE/IDEM GeoJSON polygons for forensic miss attribution...")
    mfe_indices: Dict[str, PolygonIndex] = {}
    idem_indices: Dict[str, PolygonIndex] = {}
    for zid in zones_cfg:
        mfe_p = MFE_CACHE_DIR / f"ff_uso_{zid}.json"
        if mfe_p.exists():
            mfe_indices[zid] = PolygonIndex(mfe_p)
        idem_p = IDEM_CACHE_DIR / f"{zid}_mtforest.geojson"
        if zid in MADRID_ZONES and idem_p.exists():
            idem_indices[zid] = PolygonIndex(idem_p)

    def _compact_record(rec: Dict[str, Any], diag: Dict[str, Any], mode: str) -> Dict[str, Any]:
        base = {
            "gbif_id": rec["gbif_id"],
            "zone_id": rec["zone_id"],
            "scientific_name": rec["scientific_name"],
            "year": rec["year"],
            "month": rec["month"],
            "lat": rec["lat"],
            "lon": rec["lon"],
            "row": rec["row"],
            "col": rec["col"],
            "uncertainty_m": rec["uncertainty_m"],
            "spatial_250m": rec["spatial_250m"],
            "is_open_commercial": rec["is_open_commercial"],
            "is_inaturalist": rec["is_inaturalist"],
            "locality": rec["locality"],
            "host_id": rec["host_id"],
            "host_code": rec["host_code"],
            "tree_species": rec["tree_species"],
            "fcc_pct": rec["fcc_pct"],
            "dem": rec["dem"],
            "slope_deg": rec["slope_deg"],
            "soil_ph": rec["soil_ph"],
            "soil_sand_pct": rec["soil_sand_pct"],
            "twi": rec["twi"],
            "fire_year": rec["fire_year"],
            "forest_official": rec["forest_official"],
        }
        if mode == "cardo":
            base.update(
                {
                    "open_habitat_id": rec["open_habitat_id"],
                    "open_habitat_code": rec["open_habitat_code"],
                    "open_habitat_id_prefire": rec["open_habitat_id_prefire"],
                    "open_habitat_3x3_max": rec["open_habitat_3x3_max"],
                    "open_habitat_5x5_max": rec["open_habitat_5x5_max"],
                    "dist_to_open_habitat_m": rec["dist_to_open_habitat_m"],
                    "dist_to_cardo_static_m": rec["dist_to_cardo_static_m"],
                    "cardo_static_pct": round(100.0 * rec["cardo_static"], 2),
                    "cardo_static_3x3_pct": round(100.0 * rec["cardo_static_3x3"], 2),
                    "subscores": {
                        "host": rec["cardo_host_score"],
                        "elev": rec["cardo_elev_score"],
                        "slope": rec["cardo_slope_score"],
                        "fcc": rec["cardo_fcc_score"],
                        "ph": rec["cardo_ph_score"],
                        "twi": rec["cardo_twi_score"],
                        "aspect": rec["cardo_aspect_score"],
                    },
                }
            )
        else:
            base.update(
                {
                    "dist_to_pine_m": rec["dist_to_pine_m"],
                    "niscalo_static_pct": round(100.0 * rec["niscalo_static"], 2),
                    "niscalo_static_3x3_pct": round(100.0 * rec["niscalo_static_3x3"], 2),
                    "subscores": {
                        "host": rec["niscalo_host_score"],
                        "elev": rec["niscalo_elev_score"],
                        "slope": rec["niscalo_slope_score"],
                        "fcc": rec["niscalo_fcc_score"],
                        "ph": rec["niscalo_ph_score"],
                        "twi": rec["niscalo_twi_score"],
                        "aspect": rec["niscalo_aspect_score"],
                    },
                }
            )
        base["diagnosis"] = diag
        return base

    def _diagnose_cardo_group(rows: List[Dict[str, Any]], include_all_records: bool) -> Dict[str, Any]:
        status_counts: Counter = Counter()
        open0_causes: Counter = Counter()
        open0_by_zone: Counter = Counter()
        open0_prox: Counter = Counter()
        open0_spatial250_causes: Counter = Counter()
        open_gt0_static0_causes: Counter = Counter()
        open_gt0_static0_by_zone: Counter = Counter()
        active_limiting: Counter = Counter()

        open0_dists: List[float] = []
        open0_records: List[Dict[str, Any]] = []
        open_gt0_static0_records: List[Dict[str, Any]] = []
        all_diagnosed: List[Dict[str, Any]] = []

        for rec in rows:
            zid = rec["zone_id"]
            mfe_props = mfe_indices[zid].query(rec["ux"], rec["uy"], rec["lon"], rec["lat"]) if zid in mfe_indices else None
            idem_props = idem_indices[zid].query(rec["ux"], rec["uy"], rec["lon"], rec["lat"]) if zid in idem_indices else None
            diag = _classify_cardo_pixel(rec, mfe_props, idem_props)
            status_counts[diag["status"]] += 1

            compact = _compact_record(rec, diag, "cardo")
            if include_all_records:
                all_diagnosed.append(compact)

            if diag["status"] == "open_habitat_zero":
                open0_causes[diag["primary_cause"]] += 1
                open0_by_zone[zid] += 1
                open0_prox[diag["proximity_to_open_habitat"]] += 1
                if rec["spatial_250m"]:
                    open0_spatial250_causes[diag["primary_cause"]] += 1
                open0_dists.append(rec["dist_to_open_habitat_m"])
                open0_records.append(compact)
            elif diag["status"] == "open_habitat_but_static_zero":
                open_gt0_static0_causes[diag["primary_cause"]] += 1
                open_gt0_static0_by_zone[zid] += 1
                open_gt0_static0_records.append(compact)
            else:
                active_limiting[diag.get("limiting_component", "unknown")] += 1

        # Unique pixel breakdown for open_habitat_id == 0
        open0_unique_pix = len({(x["zone_id"], x["row"], x["col"]) for x in open0_records})

        result: Dict[str, Any] = {
            "total_citations": len(rows),
            "status_breakdown": dict(status_counts),
            "open_habitat_zero_summary": {
                "count": len(open0_records),
                "unique_pixels": open0_unique_pix,
                "pct_of_total": round(100.0 * len(open0_records) / len(rows), 2) if rows else 0.0,
                "by_primary_cause": dict(open0_causes.most_common()),
                "by_primary_cause_spatial_250m_only": dict(open0_spatial250_causes.most_common()),
                "by_zone": dict(open0_by_zone.most_common()),
                "proximity_to_nearest_open_habitat": dict(open0_prox.most_common()),
                "dist_to_open_habitat_m_quantiles": {
                    "min": round(float(np.min(open0_dists)), 1),
                    "p25": round(float(np.percentile(open0_dists, 25)), 1),
                    "median": round(float(np.median(open0_dists)), 1),
                    "p75": round(float(np.percentile(open0_dists, 75)), 1),
                    "max": round(float(np.max(open0_dists)), 1),
                }
                if open0_dists
                else None,
                "pct_with_open_habitat_in_3x3_150m": round(
                    100.0 * float(np.mean([x["open_habitat_3x3_max"] > 0 for x in open0_records])), 2
                )
                if open0_records
                else 0.0,
                "pct_with_open_habitat_in_5x5_250m": round(
                    100.0 * float(np.mean([x["open_habitat_5x5_max"] > 0 for x in open0_records])), 2
                )
                if open0_records
                else 0.0,
            },
            "open_habitat_gt0_but_cardo_static_zero_summary": {
                "count": len(open_gt0_static0_records),
                "pct_of_total": round(100.0 * len(open_gt0_static0_records) / len(rows), 2) if rows else 0.0,
                "by_failed_gate": dict(open_gt0_static0_causes.most_common()),
                "by_zone": dict(open_gt0_static0_by_zone.most_common()),
                "records": open_gt0_static0_records,
            },
            "active_hits_limiting_component": dict(active_limiting.most_common()),
        }
        if include_all_records:
            result["all_citations"] = all_diagnosed
        else:
            result["open_habitat_zero_records"] = open0_records
        return result

    def _diagnose_niscalo(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        status_counts: Counter = Counter()
        miss_causes: Counter = Counter()
        miss_by_zone: Counter = Counter()
        miss_prox: Counter = Counter()
        miss_spatial250_causes: Counter = Counter()
        miss_dists: List[float] = []
        miss_records: List[Dict[str, Any]] = []

        for rec in rows:
            diag = _classify_niscalo_pixel(rec)
            status_counts[diag["status"]] += 1
            if diag["status"] != "active_hit":
                miss_causes[diag["primary_cause"]] += 1
                miss_by_zone[rec["zone_id"]] += 1
                if "proximity_to_pine" in diag:
                    miss_prox[diag["proximity_to_pine"]] += 1
                if rec["spatial_250m"]:
                    miss_spatial250_causes[diag["primary_cause"]] += 1
                miss_dists.append(rec["dist_to_pine_m"])
                miss_records.append(_compact_record(rec, diag, "niscalo"))

        return {
            "total_citations": len(rows),
            "status_breakdown": dict(status_counts),
            "static_zero_summary": {
                "count": len(miss_records),
                "pct_of_total": round(100.0 * len(miss_records) / len(rows), 2) if rows else 0.0,
                "by_primary_cause": dict(miss_causes.most_common()),
                "by_primary_cause_spatial_250m_only": dict(miss_spatial250_causes.most_common()),
                "by_zone": dict(miss_by_zone.most_common()),
                "proximity_to_nearest_pine": dict(miss_prox.most_common()),
                "dist_to_pine_m_quantiles": {
                    "min": round(float(np.min(miss_dists)), 1),
                    "p25": round(float(np.percentile(miss_dists, 25)), 1),
                    "median": round(float(np.median(miss_dists)), 1),
                    "p75": round(float(np.percentile(miss_dists, 75)), 1),
                    "max": round(float(np.max(miss_dists)), 1),
                }
                if miss_dists
                else None,
                "pct_with_active_niscalo_in_3x3_150m": round(
                    100.0 * float(np.mean([x["niscalo_static_3x3_pct"] > 0.0 for x in miss_records])), 2
                )
                if miss_records
                else 0.0,
            },
            "static_zero_records": miss_records,
        }

    diag_cardo = _diagnose_cardo_group(evaluated_by_group["cardo"], include_all_records=True)
    diag_host_cardo = _diagnose_cardo_group(evaluated_by_group["host_cardo"], include_all_records=False)
    diag_niscalo = _diagnose_niscalo(evaluated_by_group["niscalo"])

    # Read-only counterfactual sensitivity: relax ONLY cardo soil_ph.min 5.2 -> 4.5 (keep opt_low=6.2)
    prof_cardo_ph45 = dict(prof_cardo)
    prof_cardo_ph45["soil_ph"] = dict(prof_cardo["soil_ph"], min=4.5)
    ph45_car_maps: Dict[str, np.ndarray] = {}
    ph45_car_3x3_maps: Dict[str, np.ndarray] = {}
    for zid in zones_cfg:
        st = zone_stacks[zid]
        c45 = compute_static_habitat(st["layers"], prof_cardo_ph45, season_solar_key="solar_mid_autumn")["static_habitat"]
        ph45_car_maps[zid] = c45
        ph45_car_3x3_maps[zid] = maximum_filter(c45, size=3)

    # Inject counterfactual scores into bg_pools and evaluated records (strictly read-only sensitivity)
    bg_ph45_uniform: Dict[str, np.ndarray] = {}
    bg_ph45_open: Dict[str, np.ndarray] = {}
    ph45_zone_active: Dict[str, float] = {}
    rng_cf = np.random.default_rng(SEED)
    for zid in zones_cfg:
        st = zone_stacks[zid]
        grid = st["grid"]
        h, w = grid.height, grid.width
        n_cells = h * w
        u_idx = rng_cf.choice(n_cells, size=min(BG_PER_ZONE, n_cells), replace=False)
        bg_ph45_uniform[zid] = ph45_car_maps[zid][u_idx // w, u_idx % w].astype(np.float64)
        open_idx = np.flatnonzero((st["open_id"] > 0).ravel())
        if len(open_idx):
            o_take = rng_cf.choice(open_idx, size=min(BG_PER_ZONE, len(open_idx)), replace=False)
            bg_ph45_open[zid] = ph45_car_maps[zid][o_take // w, o_take % w].astype(np.float64)
        else:
            bg_ph45_open[zid] = np.array([], dtype=np.float64)
        ph45_zone_active[zid] = round(100.0 * float(np.mean(ph45_car_maps[zid] > 0.0)), 2)

    ph45_sensitivity: Dict[str, Any] = {
        "description": (
            "Read-only counterfactual sensitivity test: relax ONLY cardo.soil_ph.min from 5.2 to 4.5 "
            "(preserving opt_low=6.2 so neutral/calcareous pastures remain optimal while granite pH 5.1-5.25 "
            "pastures receive reduced non-zero suitability instead of being hard-zeroed)."
        ),
        "zone_cardo_active_pct_ph45": ph45_zone_active,
        "groups": {},
    }
    for grp_name in ("cardo", "host_cardo"):
        g_rows = evaluated_by_group[grp_name]
        if not g_rows:
            continue
        p_by_z: Dict[str, np.ndarray] = defaultdict(list)  # type: ignore[assignment]
        p_open_by_z: Dict[str, np.ndarray] = defaultdict(list)  # type: ignore[assignment]
        vals = []
        for x in g_rows:
            v = float(ph45_car_maps[x["zone_id"]][x["row"], x["col"]])
            vals.append(v)
            p_by_z[x["zone_id"]].append(v)  # type: ignore[attr-defined]
            if x["open_habitat_id"] > 0:
                p_open_by_z[x["zone_id"]].append(v)  # type: ignore[attr-defined]
        p_by_z_arr = {z: np.array(vs, dtype=np.float64) for z, vs in p_by_z.items()}
        p_open_by_z_arr = {z: np.array(vs, dtype=np.float64) for z, vs in p_open_by_z.items()}
        zm_auc_u, zm_ci_u = _zone_matched_auc_and_ci(p_by_z_arr, bg_ph45_uniform, rng_cf)
        zm_auc_o, zm_ci_o = _zone_matched_auc_and_ci(p_open_by_z_arr, bg_ph45_open, rng_cf)
        ph45_sensitivity["groups"][grp_name] = {
            "n_pos": len(g_rows),
            "active_gt0_pct_current_ph52": round(
                100.0 * float(np.mean([x["cardo_static"] > 0.0 for x in g_rows])), 2
            ),
            "active_gt0_pct_ph45": round(100.0 * float(np.mean(np.array(vals) > 0.0)), 2),
            "roc_auc_zm_vs_uniform_ph45": _safe_round(zm_auc_u, 4),
            "roc_auc_zm_vs_uniform_ph45_ci95": list(zm_ci_u) if zm_ci_u else None,
            "roc_auc_zm_within_open_habitat_ph45": _safe_round(zm_auc_o, 4),
            "roc_auc_zm_within_open_habitat_ph45_ci95": list(zm_ci_o) if zm_ci_o else None,
        }

    # -----------------------------------------------------------------------
    # Assemble final JSON report
    # -----------------------------------------------------------------------
    report: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "description": (
                "Honest blind spatial benchmark of niscalo & cardo static habitat models and landcover.npz "
                "across all 8 active zones against real GBIF occurrences."
            ),
            "pixel_resolution_m": 50,
            "primary_sampling": "exact_single_pixel_both_pos_and_bg",
            "secondary_gps_sensitivity": "symmetric_3x3_max_150m_applied_identically_to_pos_and_bg",
            "background_per_zone": BG_PER_ZONE,
            "random_seed": SEED,
            "bootstrap_draws": N_BOOT,
            "season_solar_key": "solar_mid_autumn",
            "datasets": {
                "eval_all_file": str(EVAL_ALL_PATH.relative_to(ROOT)),
                "eval_all_total_records_iberia": len(records),
                "open_commercial_file": str(OPEN_PATH.relative_to(ROOT)),
                "open_commercial_total_records_iberia": open_records_count,
                "in_8_zones_counts": {
                    "niscalo_eval_all": len(evaluated_by_group["niscalo"]),
                    "niscalo_open_commercial": sum(1 for x in evaluated_by_group["niscalo"] if x["is_open_commercial"]),
                    "cardo_eval_all": len(evaluated_by_group["cardo"]),
                    "cardo_open_commercial": sum(1 for x in evaluated_by_group["cardo"] if x["is_open_commercial"]),
                    "host_cardo_eval_all": len(evaluated_by_group["host_cardo"]),
                    "host_cardo_open_commercial": sum(1 for x in evaluated_by_group["host_cardo"] if x["is_open_commercial"]),
                },
                "multi_zone_overlap_deduplicated": overlap_count,
                "outside_grid_bbox_edge": outside_grid_count,
            },
            "caveats": [
                "Static habitat only (no meteorological/phenological fruiting score). Temporal dynamics are not tested here.",
                "GBIF/iNaturalist presence-only data has strong spatial observer bias (heavier near Madrid roads/trails than Soria/Avila). Zone-matched ROC-AUC controls for inter-zone bias, but within-zone road/trail bias remains.",
                "Pleurotus eryngii (cardo) inside the 8 mountain zones has very small N (n=14 eval_all, n=0 open_commercial); inspect unique-pixel count and bootstrap 95% CIs before drawing strong statistical claims.",
                "Historical GBIF records span years before 2025-2026 wildfires; prefire (fires=False) metrics are reported alongside live (fires=True).",
            ],
        },
        "zone_habitat_inventory": zone_inventory,
        "benchmarks": benchmarks,
        "counterfactual_cardo_ph_min_45": ph45_sensitivity,
        "gap_diagnostics": {
            "cardo_pleurotus_eryngii": diag_cardo,
            "host_cardo_eryngium_campestre": diag_host_cardo,
            "niscalo_lactarius_deliciosus": diag_niscalo,
        },
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # -----------------------------------------------------------------------
    # Concise console summary
    # -----------------------------------------------------------------------
    print(f"\nWrote {OUT_PATH}")
    print("\n=== HONEST SPATIAL BENCHMARK SUMMARY (EXACT SINGLE PIXEL, LIVE fires=True) ===")
    for label, key in (
        ("NISCALO model vs niscalo GBIF", "niscalo_model_vs_niscalo_gbif"),
        ("CARDO model vs cardo GBIF", "cardo_model_vs_cardo_gbif"),
        ("LANDCOVER open_weight vs cardo GBIF", "landcover_open_weight_vs_cardo_gbif"),
        ("CARDO model vs Eryngium host GBIF", "cardo_model_vs_host_eryngium_gbif"),
        ("LANDCOVER open_weight vs Eryngium host GBIF", "landcover_open_weight_vs_host_eryngium_gbif"),
    ):
        print(f"\n--- {label} ---")
        for sname in ("eval_all", "eval_all_spatial_250m", "eval_all_unique_pixels", "open_commercial"):
            blk = benchmarks[key]["live_fires_true"].get(sname, {})
            if blk.get("n_pos", 0) == 0:
                print(f"  {sname:28s}: n=0")
                continue
            u = blk["controls"]["uniform"]
            extra = ""
            if "forest" in blk["controls"]:
                c = blk["controls"]["forest"]
                extra += f" | vs forest(n={c['n_pos_in_domain']})={c['roc_auc_zone_matched']}"
            if "pine" in blk["controls"]:
                c = blk["controls"]["pine"]
                extra += f" | vs pine(n={c['n_pos_in_domain']})={c['roc_auc_zone_matched']}"
            if "treeless" in blk["controls"]:
                c = blk["controls"]["treeless"]
                extra += f" | vs treeless(n={c['n_pos_in_domain']})={c['roc_auc_zone_matched']}"
            if "open_habitat" in blk["controls"]:
                c = blk["controls"]["open_habitat"]
                extra += f" | vs open(n={c['n_pos_in_domain']})={c['roc_auc_zone_matched']}"
            print(
                f"  {sname:28s}: n={blk['n_pos']:3d} (uniq={blk['n_unique_pixels']:3d}) "
                f"AUC_zm={u['roc_auc_zone_matched']} {u['roc_auc_zone_matched_ci95']} "
                f"AUC_pool8={u['roc_auc_pooled_all_8_zones']} "
                f"sym3x3_zm={u['symmetric_3x3_roc_auc_zone_matched']} "
                f"active>0={blk['pos_active_gt0_pct']}% (bg={blk['bg_uniform_zone_matched_active_gt0_pct']}%, "
                f"{blk['active_enrichment_ratio']}x){extra}"
            )

    print("\n=== GAP DIAGNOSTICS ===")
    print("CARDO (P. eryngii) status:", diag_cardo["status_breakdown"])
    print("  open_habitat==0 causes:", diag_cardo["open_habitat_zero_summary"]["by_primary_cause"])
    print("  open>0 but static==0 gates:", diag_cardo["open_habitat_gt0_but_cardo_static_zero_summary"]["by_failed_gate"])
    print("HOST_CARDO (Eryngium campestre) status:", diag_host_cardo["status_breakdown"])
    print("  open_habitat==0 causes:", diag_host_cardo["open_habitat_zero_summary"]["by_primary_cause"])
    print("  open>0 but static==0 gates:", diag_host_cardo["open_habitat_gt0_but_cardo_static_zero_summary"]["by_failed_gate"])
    print("NISCALO (L. deliciosus/sanguifluus) status:", diag_niscalo["status_breakdown"])
    print("  static==0 causes:", diag_niscalo["static_zero_summary"]["by_primary_cause"])
    print("\n=== COUNTERFACTUAL SENSITIVITY: cardo soil_ph.min 5.2 -> 4.5 (opt_low=6.2 kept) ===")
    print(json.dumps(ph45_sensitivity, indent=2))


if __name__ == "__main__":
    main()

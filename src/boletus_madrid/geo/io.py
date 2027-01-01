"""Raster grid representation and I/O (NPZ + JSON metadata + GeoTIFF export)."""

from dataclasses import dataclass, asdict
import json
import os
from pathlib import Path
from typing import Dict, Optional, Tuple
import numpy as np
import tifffile


@dataclass
class GridSpec:
    """Affine georeferenced raster grid in EPSG:25830 (North-up)."""

    crs: str
    min_x: float
    max_y: float
    resolution_m: float
    width: int
    height: int

    @property
    def max_x(self) -> float:
        return self.min_x + self.width * self.resolution_m

    @property
    def min_y(self) -> float:
        return self.max_y - self.height * self.resolution_m

    def xy_to_rowcol(self, x: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        col = (x - self.min_x) / self.resolution_m - 0.5
        row = (self.max_y - y) / self.resolution_m - 0.5
        return row, col

    def rowcol_to_xy(self, row: np.ndarray, col: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        x = self.min_x + (col + 0.5) * self.resolution_m
        y = self.max_y - (row + 0.5) * self.resolution_m
        return x, y

    def meshgrid_xy(self) -> Tuple[np.ndarray, np.ndarray]:
        cols = np.arange(self.width, dtype=np.float64)
        rows = np.arange(self.height, dtype=np.float64)
        x = self.min_x + (cols + 0.5) * self.resolution_m
        y = self.max_y - (rows + 0.5) * self.resolution_m
        return np.meshgrid(x, y)


def save_raster_stack(out_dir: Path, grid: GridSpec, layers: Dict[str, np.ndarray]) -> None:
    """Persist multi-layer raster stack in compressed NPZ + JSON metadata + GeoTIFF preview."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "grid_meta.json", "w", encoding="utf-8") as f:
        json.dump(asdict(grid), f, indent=2)

    np.savez_compressed(out_dir / "layers.npz", **{k: v.astype(np.float32) for k, v in layers.items()})

    # Export key rasters as standard GeoTIFFs for QGIS inspection
    geotiff_dir = out_dir / "geotiff"
    geotiff_dir.mkdir(exist_ok=True)
    for key in ("dem", "slope_deg", "aspect_deg", "twi", "fcc_pct", "solar_oct", "soil_ph"):
        if key in layers:
            tifffile.imwrite(str(geotiff_dir / f"{key}.tif"), layers[key].astype(np.float32))


def load_raster_stack(
    in_dir: Path, official_legal: bool = True, fires: Optional[bool] = None, forest: bool = True
) -> Tuple[GridSpec, Dict[str, np.ndarray]]:
    """Load persisted multi-layer raster stack; `legal.npz` (official boundaries), if present, wins.

    `forest.npz` replaces the trees and soil that were made up from altitude with official maps.

    `fire.npz` removes the host tree where the forest burnt after the forest map was made. Studies about
    past years need the forest as it was: pass `fires=False` or set BOLETARIA_IGNORE_FIRES=1.
    """
    with open(in_dir / "grid_meta.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    grid = GridSpec(**meta)
    with np.load(in_dir / "layers.npz") as npz:
        layers = {k: npz[k] for k in npz.files}
    forest_path = in_dir / "forest.npz"
    if forest and forest_path.exists():
        with np.load(forest_path) as real:
            if real["host_id"].shape != (grid.height, grid.width):
                raise ValueError(f"{forest_path} no coincide con la malla: ejecuta scripts/build_forest_layers.py")
            layers["host_id"] = real["host_id"].astype(np.float32)
            layers["tree_species"] = real["tree_species"].astype(np.float32)
            layers["forest_official"] = real["forest_official"].astype(np.float32)
            # -1 = no official value there: keep the previous one
            for key, scale in (("fcc_pct", 1.0), ("soil_ph_x100", 0.01), ("soil_sand_pct", 1.0)):
                name = key.replace("_x100", "")
                layers[name] = np.where(real[key] >= 0, real[key] * scale, layers[name]).astype(np.float32)
    landcover_path = in_dir / "landcover.npz"
    if landcover_path.exists():
        with np.load(landcover_path) as lc:
            if lc["open_habitat_id"].shape != (grid.height, grid.width):
                raise ValueError(f"{landcover_path} no coincide con la malla: ejecuta scripts/build_landcover_layers.py")
            layers["open_habitat_id"] = lc["open_habitat_id"].astype(np.float32)
    access_path = in_dir / "access.npz"
    if access_path.exists():
        with np.load(access_path) as acc_npz:
            walk = acc_npz["walk_min"]
        if walk.shape != (grid.height, grid.width):
            raise ValueError(f"{access_path} no coincide con la malla: ejecuta scripts/build_access_layers.py")
        layers["walk_min"] = walk.astype(np.float32)
    legal_path = in_dir / "legal.npz"
    if official_legal and legal_path.exists():
        with np.load(legal_path) as legal:
            for k in legal.files:
                if legal[k].shape != (grid.height, grid.width):
                    raise ValueError(f"{legal_path} no coincide con la malla: ejecuta scripts/build_legal_layers.py")
                layers[k] = legal[k].astype(np.float32)
    fire_path = in_dir / "fire.npz"
    if fires is None:
        fires = os.environ.get("BOLETARIA_IGNORE_FIRES") != "1"
    if fires and fire_path.exists() and "host_id" in layers:
        with np.load(fire_path) as fire:
            burnt = fire["fire_year"] > 0
            if burnt.shape != (grid.height, grid.width):
                raise ValueError(f"{fire_path} no coincide con la malla: ejecuta scripts/build_fire_layers.py")
            severity = fire["fire_dnbr"].astype(np.float32) / 1000.0
            layers["fire_year"] = fire["fire_year"].astype(np.float32)
        layers["fire_dnbr"] = severity
        layers["host_id"] = np.where(burnt, 0.0, layers["host_id"]).astype(np.float32)
        if "open_habitat_id" in layers:
            layers["open_habitat_id"] = np.where(burnt, 0.0, layers["open_habitat_id"]).astype(np.float32)
        if "fcc_pct" in layers:
            # dNBR 0.66 is the usual threshold for total canopy loss
            layers["fcc_pct"] = (layers["fcc_pct"] * (1.0 - np.clip(severity / 0.66, 0.0, 1.0))).astype(np.float32)
    return grid, layers


def sample_bilinear(arr: np.ndarray, row: np.ndarray, col: np.ndarray, fill: float = np.nan) -> np.ndarray:
    """Vectorized bilinear interpolation on a 2D array at fractional (row, col) coordinates."""
    h, w = arr.shape
    row = np.asarray(row, dtype=np.float64)
    col = np.asarray(col, dtype=np.float64)

    valid = (row >= 0.0) & (row <= h - 1.0) & (col >= 0.0) & (col <= w - 1.0)
    r0 = np.clip(np.floor(row).astype(np.int64), 0, h - 1)
    c0 = np.clip(np.floor(col).astype(np.int64), 0, w - 1)
    r1 = np.clip(r0 + 1, 0, h - 1)
    c1 = np.clip(c0 + 1, 0, w - 1)

    dr = row - r0
    dc = col - c0

    v00 = arr[r0, c0]
    v01 = arr[r0, c1]
    v10 = arr[r1, c0]
    v11 = arr[r1, c1]

    out = (
        v00 * (1.0 - dr) * (1.0 - dc)
        + v01 * (1.0 - dr) * dc
        + v10 * dr * (1.0 - dc)
        + v11 * dr * dc
    )
    return np.where(valid, out, fill)

#!/usr/bin/env python3
"""Ingest official IDECyL GESFOR/MFE25 forest species (host_id) and canopy cover (fcc_pct) into Soria & Segovia zones.

Superseded by scripts/build_forest_layers.py: GESFOR only covers managed public forests, and everything else
kept trees made up from altitude. `forest.npz` wins over whatever this script writes.
"""

from __future__ import annotations

import json
from pathlib import Path
import time
import numpy as np

from boletus_madrid.config import DATA_DIR
from boletus_madrid.geo.io import load_raster_stack, save_raster_stack
from boletus_madrid.geo.vector_ingest import (
    map_mfe25_properties_to_fcc,
    map_mfe25_properties_to_host,
    rasterize_geojson_polygons,
)

TARGET_ZONES = ("soria_pinar_grande", "soria_urbion", "segovia_montes", "avila_gredos")


def main() -> None:
    mfe_dir = DATA_DIR / "raw" / "mfe25_cyl"
    for zid in TARGET_ZONES:
        gj_path = mfe_dir / f"{zid}_tipmas.geojson"
        if not gj_path.exists():
            raise SystemExit(f"No existe {gj_path}")
        zdir = DATA_DIR / "zones" / zid
        t0 = time.perf_counter()
        grid, layers = load_raster_stack(zdir, official_legal=False, fires=False, forest=False)
        gj = json.loads(gj_path.read_text(encoding="utf-8"))

        # Rasterize real host_id from IDECyL GESFOR/MFE25
        real_host = rasterize_geojson_polygons(
            gj,
            grid,
            value_fn=lambda props: float(map_mfe25_properties_to_host(props)),
            default_value=0.0,
            coords_are_wgs84=True,
        )
        # Rasterize real canopy cover (fcc_pct) where available; fallback to host-based prior for uncovered cells
        real_fcc = rasterize_geojson_polygons(
            gj,
            grid,
            value_fn=map_mfe25_properties_to_fcc,
            default_value=-1.0,
            coords_are_wgs84=True,
        )
        # Keep existing host_id/fcc_pct ONLY where GESFOR has no polygon coverage at all (e.g. non-managed private enclaves)?
        # Better: detect polygon coverage mask so we know where official forest polygons exist
        cov_mask = rasterize_geojson_polygons(
            gj,
            grid,
            value_fn=lambda _props: 1.0,
            default_value=0.0,
            coords_are_wgs84=True,
        ) > 0.5

        cov_pct = float(np.mean(cov_mask) * 100.0)
        # Where official polygons exist, use exact official host_id and FCC
        new_host = np.where(cov_mask, real_host, layers["host_id"]).astype(np.float32)
        has_fcc = cov_mask & (real_fcc >= 0.0)
        new_fcc = np.where(has_fcc, np.clip(real_fcc, 0.0, 98.0), layers["fcc_pct"]).astype(np.float32)

        layers["host_id"] = new_host
        layers["fcc_pct"] = new_fcc
        save_raster_stack(zdir, grid, layers)

        vals, cnts = np.unique(new_host.astype(int), return_counts=True)
        dist = {int(v): round(float(c) / new_host.size * 100.0, 1) for v, c in zip(vals, cnts)}
        print(
            f"[{zid}] MFE25/GESFOR ingerido en {time.perf_counter() - t0:.2f}s | "
            f"cobertura oficial={cov_pct:.1f}% | fcc_mean={float(new_fcc.mean()):.1f}% | host_dist%={dist}"
        )


if __name__ == "__main__":
    main()

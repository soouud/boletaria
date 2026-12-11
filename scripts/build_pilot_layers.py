#!/usr/bin/env python3
"""Build and persist static terrain, TWI, 3D solar radiation, vegetation, soil, and legal layers."""

import argparse
from pathlib import Path
import time

from boletus_madrid.config import DATA_DIR, load_pilot_config, load_zones_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers, build_zone_static_layers


def main() -> None:
    parser = argparse.ArgumentParser(description="Build static raster stacks for Madrid study zones.")
    parser.add_argument("--zone", default=None, help="Specific zone_id from config/madrid_zones.yaml.")
    parser.add_argument("--all-zones", action="store_true", help="Build all 4 Madrid zones.")
    parser.add_argument("--dem", type=Path, default=None, help="Optional external CNIG MDT GeoTIFF path.")
    parser.add_argument("--resolution", type=float, default=None, help="Override grid resolution (meters).")
    parser.add_argument("--out", type=Path, default=None, help="Output directory (single zone mode).")
    args = parser.parse_args()

    zones_cfg = load_zones_config()

    if args.all_zones:
        for zid, zcfg in zones_cfg.items():
            if args.resolution is not None:
                zcfg.resolution_m = args.resolution
            out_dir = DATA_DIR / "zones" / zid
            t0 = time.perf_counter()
            print(f"[{zid}] Construyendo '{zcfg.name}' ({zcfg.resolution_m} m, {zcfg.crs})...")
            grid, layers = build_zone_static_layers(zcfg)
            save_raster_stack(out_dir, grid, layers)
            print(f"  -> OK en {time.perf_counter() - t0:.2f} s ({grid.width}x{grid.height}) en {out_dir}")
        return

    if args.zone:
        if args.zone not in zones_cfg:
            raise SystemExit(f"Zona desconocida '{args.zone}'. Opciones: {list(zones_cfg.keys())}")
        zcfg = zones_cfg[args.zone]
        if args.resolution is not None:
            zcfg.resolution_m = args.resolution
        out_dir = args.out or (DATA_DIR / "zones" / args.zone)
        t0 = time.perf_counter()
        print(f"[{args.zone}] Construyendo '{zcfg.name}' ({zcfg.resolution_m} m)...")
        grid, layers = build_zone_static_layers(zcfg, dem_override_path=args.dem)
        save_raster_stack(out_dir, grid, layers)
        print(f"Listo en {time.perf_counter() - t0:.2f} s ({grid.width}x{grid.height}) en {out_dir}")
        return

    cfg = load_pilot_config()
    if args.resolution is not None:
        cfg.resolution_m = args.resolution
    out_dir = args.out or (DATA_DIR / "pilot_guadarrama")
    t0 = time.perf_counter()
    print(f"Construyendo capas estáticas para '{cfg.name}' ({cfg.resolution_m} m, {cfg.crs})...")
    grid, layers = build_pilot_static_layers(cfg, dem_override_path=args.dem)
    save_raster_stack(out_dir, grid, layers)
    print(f"Listo en {time.perf_counter() - t0:.2f} s ({grid.width}x{grid.height}) en {out_dir}")


if __name__ == "__main__":
    main()

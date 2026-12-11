#!/usr/bin/env python3
"""Run the Boletus Madrid 3D API and interactive WebGIS viewer."""

import argparse

from boletus_madrid.api.server import create_app
from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_zone_static_layers


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch Boletus Madrid 3D map server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8050)
    args = parser.parse_args()

    zones_cfg = load_zones_config()
    for zid, zcfg in zones_cfg.items():
        zdir = DATA_DIR / "zones" / zid
        if not (zdir / "layers.npz").exists():
            print(f"[{zid}] Capas no encontradas; generándolas automáticamente...")
            grid, layers = build_zone_static_layers(zcfg)
            save_raster_stack(zdir, grid, layers)

    app = create_app()
    print(f"Servidor 3D multi-zona activo en http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()

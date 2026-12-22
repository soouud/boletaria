#!/usr/bin/env python3
"""Replace synthetic host vegetation or legal zones in a built zone stack with official MFE25 / IDEM GeoJSONs."""

import argparse
from pathlib import Path

from boletus_madrid.config import DATA_DIR
from boletus_madrid.geo.io import load_raster_stack, save_raster_stack
from boletus_madrid.geo.vector_ingest import ingest_legal_geojson, ingest_mfe25_geojson


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest official MFE25 / IDEM GeoJSON layers into a zone stack.")
    parser.add_argument("--zone", required=True, help="Zone ID (e.g. guadarrama_lozoya, sierra_rincon).")
    parser.add_argument("--mfe25", type=Path, default=None, help="Path to MFE25 GeoJSON (WGS84 or EPSG:25830).")
    parser.add_argument("--parque-nacional", type=Path, default=None, help="Path to Parque Nacional / Reserva GeoJSON.")
    parser.add_argument("--cotos-mup", type=Path, default=None, help="Path to IDEM MUP / Coto Regulado GeoJSON.")
    parser.add_argument("--utm", action="store_true", help="Set if input GeoJSON coordinates are already EPSG:25830.")
    args = parser.parse_args()

    zone_dir = DATA_DIR / "zones" / args.zone
    grid, layers = load_raster_stack(zone_dir, official_legal=False, fires=False, forest=False)
    is_wgs84 = not args.utm

    if args.mfe25:
        print(f"Rasterizando MFE25 desde {args.mfe25}...")
        layers["host_id"] = ingest_mfe25_geojson(args.mfe25, grid, coords_are_wgs84=is_wgs84)

    if args.cotos_mup:
        print(f"Aplicando capa de Cotos / MUP desde {args.cotos_mup}...")
        layers["legal_zone"] = ingest_legal_geojson(args.cotos_mup, grid, zone_code=1, base_legal=layers["legal_zone"], coords_are_wgs84=is_wgs84)

    if args.parque_nacional:
        print(f"Aplicando capa de Parque Nacional / Reserva Prohibida desde {args.parque_nacional}...")
        layers["legal_zone"] = ingest_legal_geojson(args.parque_nacional, grid, zone_code=0, base_legal=layers["legal_zone"], coords_are_wgs84=is_wgs84)

    save_raster_stack(zone_dir, grid, layers)
    print(f"Capas actualizadas correctamente en {zone_dir}")


if __name__ == "__main__":
    main()

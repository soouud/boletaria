#!/usr/bin/env python3
"""Genera `data/climate/<comarca>_2016_2025.json.gz`: tiempo diario real de 10 años en las 8 comarcas.

Es la base del potencial «habitual» de una fecha (mapa, ficha, chat y calendario). Va en el repositorio para que todas
las máquinas den lo mismo: sin él, la app usaba una media mensual fija que saltaba el día 1 de cada mes.
Datos: ERA5 y ERA5-Land (Copernicus), servidos en abierto por Open-Meteo en AWS (CC BY 4.0). Centro de cada comarca.
Mismo formato que sync_historical_10y.py: temperatura media y mínima, lluvia, viento MEDIO diario y ET0.

Uso:  pip install omfiles requests && PYTHONPATH=src:scripts python3 scripts/build_climate_archive.py
"""

from __future__ import annotations

import gzip
import json

import numpy as np

import run_external_validation as ext
import run_honest_validation as hv
from boletus_madrid.config import DATA_DIR, load_zones_config

START, END = 2016, 2025
OUT = DATA_DIR / "climate"


def main() -> None:
    cfg = load_zones_config()
    centre = {z: (0.5 * (c.bbox_wgs84.min_lat + c.bbox_wgs84.max_lat), 0.5 * (c.bbox_wgs84.min_lon + c.bbox_wgs84.max_lon))
              for z, c in cfg.items()}
    cells = {z: (round(la, 1), round(lo, 1)) for z, (la, lo) in centre.items()}
    ext.ERA5 = DATA_DIR / "weather_cache" / "climate_era5.npz"  # caché propia: no pisa la de la validación
    ext.ERA5.unlink(missing_ok=True) if ext.ERA5.exists() and not set(
        f"{a:.1f},{b:.1f}" for a, b in cells.values()) <= set(np.load(ext.ERA5)["cells"]) else None
    series = ext.load_cells(sorted(set(cells.values())))
    names = list(cells)
    elev = [float(a[0]) for a in hv._read_points("data/copernicus_era5_land/static/HSURF.om", 0.1, [cells[z] for z in names], static=True)]
    OUT.mkdir(parents=True, exist_ok=True)
    for z, height in zip(names, elev):
        ok, s = series[cells[z]]
        records = {}
        for i, d in enumerate(s.dates):
            if f"{START - 1}-11-01" <= d <= f"{END}-12-31":  # dos meses antes: enero mira 45 días atrás
                if not ok[i]:
                    raise RuntimeError(f"{z}: falta {d}")
                records[d] = [round(float(s.temp_2m_c[i]), 1), round(float(s.temp_min_c[i]), 1), round(max(0.0, float(s.precip_mm[i])), 1),
                              round(float(s.wind_kmh[i]), 1), round(max(0.2, float(s.et0_mm[i])), 1)]
        body = json.dumps({
            "start_year": START, "end_year": END, "elevation_m": round(height, 1), "wind": "mean",
            "source": "ERA5 / ERA5-Land (Copernicus) vía Open-Meteo, CC BY 4.0",
            "fields": ["temp_2m_c", "temp_min_c", "precip_mm", "wind_kmh", "et0_mm"], "records": records}, separators=(",", ":"))
        path = OUT / f"{z}_{START}_{END}.json.gz"
        path.write_bytes(gzip.compress(body.encode("utf-8"), 9, mtime=0))
        v = np.array(list(records.values()))
        print(f"{z:20s} {len(records)} días, {height:.0f} m, {v[:, 0].mean():.1f} °C, {v[:, 2].sum() / 10:.0f} mm/año, {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

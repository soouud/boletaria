"""Production WSGI entrypoint for Boletaria / Boletus Madrid (Gunicorn / Cloud Run)."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

# Ensure Matplotlib and scientific libraries have a writable cache dir in containers.
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
try:
    Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
except OSError:
    pass

from flask import Flask

from boletus_madrid.api.server import create_app
from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_zone_static_layers


def _configure_logging() -> logging.Logger:
    level_name = os.environ.get("BOLETARIA_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )
    else:
        root_logger.setLevel(level)
    return logging.getLogger("boletus_madrid.wsgi")


logger = _configure_logging()


def ensure_zone_static_layers(data_dir: Optional[Path] = None) -> int:
    """Guarantee that static raster stacks exist for every configured Madrid zone."""
    base_dir = data_dir or DATA_DIR
    zones_cfg = load_zones_config()
    generated = 0
    for zid, zcfg in zones_cfg.items():
        zdir = base_dir / "zones" / zid
        layers_path = zdir / "layers.npz"
        if not layers_path.exists():
            logger.info("[%s] Static layers missing at %s; generating...", zid, layers_path)
            grid, layers = build_zone_static_layers(zcfg)
            save_raster_stack(zdir, grid, layers)
            generated += 1
    logger.info(
        "Zone static layers ready (%d total, %d newly generated).",
        len(zones_cfg),
        generated,
    )
    return len(zones_cfg)


def build_wsgi_app() -> Flask:
    """Initialize required runtime directories, zone layers, and the Flask application."""
    for subdir in ("weather_cache", "tile_cache", "vision_images", "users", "permits"):
        try:
            (DATA_DIR / subdir).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.warning("Could not ensure data subdir %s: %s", subdir, exc)

    ensure_zone_static_layers(DATA_DIR)
    flask_app = create_app()
    logger.info(
        "Boletaria WSGI app initialized (env=%s, storage=%s, mpl=%s).",
        os.environ.get("BOLETARIA_ENV", "development"),
        os.environ.get("BOLETARIA_STORAGE_BACKEND", "local"),
        os.environ.get("MPLCONFIGDIR", ""),
    )
    return flask_app


app = build_wsgi_app()

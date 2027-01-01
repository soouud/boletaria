"""Configuration loading utilities."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import time
from typing import Any, Dict, List
import yaml


_DEFAULT_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(os.environ["BOLETARIA_PROJECT_ROOT"]).resolve() if os.environ.get("BOLETARIA_PROJECT_ROOT") else _DEFAULT_ROOT
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"


def use_madrid_time() -> None:
    """«Today» is Spain's day everywhere. Servers run in UTC, where between 00:00 and 02:00 it is still yesterday."""
    os.environ["TZ"] = "CET-1CEST,M3.5.0,M10.5.0/3"  # written out: slim images carry no time zone data
    if hasattr(time, "tzset"):
        time.tzset()


def load_dotenv_if_present(env_path: Path = None) -> None:
    """Load key=value pairs from project .env into os.environ without overriding existing vars."""
    path = env_path or (PROJECT_ROOT / ".env")
    if not path.exists():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        pass


load_dotenv_if_present()


@dataclass
class BBoxWGS84:
    min_lon: float
    max_lon: float
    min_lat: float
    max_lat: float


@dataclass
class PilotConfig:
    name: str
    crs: str
    bbox_wgs84: BBoxWGS84
    resolution_m: float
    solar_reference_days: Dict[str, int]
    data_sources: Dict[str, Any]


def load_pilot_config(path: Path = None) -> PilotConfig:
    cfg_path = path or (CONFIG_DIR / "pilot_guadarrama.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    pilot = raw["pilot"]
    bbox = pilot["bbox_wgs84"]
    return PilotConfig(
        name=pilot["name"],
        crs=pilot["crs"],
        bbox_wgs84=BBoxWGS84(
            min_lon=float(bbox["min_lon"]),
            max_lon=float(bbox["max_lon"]),
            min_lat=float(bbox["min_lat"]),
            max_lat=float(bbox["max_lat"]),
        ),
        resolution_m=float(pilot["resolution_m"]),
        solar_reference_days={k: int(v) for k, v in pilot["solar_reference_days"].items()},
        data_sources=raw.get("data_sources", {}),
    )


def load_species_profiles(path: Path = None) -> Dict[str, Dict[str, Any]]:
    cfg_path = path or (CONFIG_DIR / "species_profiles.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return raw["species"]


@dataclass
class ZoneConfig:
    zone_id: str
    name: str
    short_name: str
    region: str
    crs: str
    bbox_wgs84: BBoxWGS84
    resolution_m: float
    ref_station: Dict[str, Any]
    description: str
    camera: Dict[str, Any]
    solar_reference_days: Dict[str, int]
    data_sources: Dict[str, Any]
    province: str = "Madrid"
    stations: List[Dict[str, Any]] = field(default_factory=list)
    national_maps: bool = False
    hidden: bool = False
    elevation_shift_m: float = 0.0  # metres to add so that the height means what it means in Guadarrama: see `elevation_shift`


def hidden_zones_enabled() -> bool:
    """The comarcas marked `hidden` are built and examined but not offered. They can only be seen outside production."""
    production = os.environ.get("BOLETARIA_ENV", "").strip().lower() == "production" or bool(os.environ.get("K_SERVICE"))
    return os.environ.get("BOLETARIA_HIDDEN_ZONES") == "1" and not production


def load_zones_config(path: Path = None, include_hidden: bool = False) -> Dict[str, ZoneConfig]:
    """Load all study zones from config/madrid_zones.yaml. The hidden ones are left out unless asked for."""
    show_hidden = include_hidden or hidden_zones_enabled()
    pilot_cfg = load_pilot_config()
    cfg_path = path or (CONFIG_DIR / "madrid_zones.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    out: Dict[str, ZoneConfig] = {}
    for zid, z in raw["zones"].items():
        if z.get("hidden") and not show_hidden:
            continue
        b = z["bbox_wgs84"]
        out[zid] = ZoneConfig(
            zone_id=zid,
            name=z["name"],
            short_name=z["short_name"],
            region=z["region"],
            crs=z["crs"],
            bbox_wgs84=BBoxWGS84(
                min_lon=float(b["min_lon"]),
                max_lon=float(b["max_lon"]),
                min_lat=float(b["min_lat"]),
                max_lat=float(b["max_lat"]),
            ),
            resolution_m=float(z["resolution_m"]),
            ref_station=z.get("ref_station", {}),
            description=z.get("description", ""),
            camera=z.get("camera", {}),
            solar_reference_days=pilot_cfg.solar_reference_days,
            data_sources=pilot_cfg.data_sources,
            province=str(z.get("province", "Madrid")),
            stations=list(z.get("stations") or []),
            national_maps=bool(z.get("national_maps")),
            hidden=bool(z.get("hidden")),
            elevation_shift_m=float(z.get("elevation_shift_m") or 0.0),
        )
    return out


def load_regional_zones() -> Dict[str, ZoneConfig]:
    """The zones built from the maps of Madrid and Castilla y León. The others come from scripts/build_zone.py."""
    return {zid: z for zid, z in load_zones_config().items() if not z.national_maps}

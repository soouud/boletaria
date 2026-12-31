"""Configuration loading utilities."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Any, Dict, List
import yaml


_DEFAULT_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(os.environ["BOLETARIA_PROJECT_ROOT"]).resolve() if os.environ.get("BOLETARIA_PROJECT_ROOT") else _DEFAULT_ROOT
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"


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


def trial_zones_enabled() -> bool:
    """Zones still being tested (config/trial_zones.yaml): only on request, and never in production."""
    production = os.environ.get("BOLETARIA_ENV", "").strip().lower() == "production"
    return os.environ.get("BOLETARIA_TRIAL_ZONES") == "1" and not production


def load_zones_config(path: Path = None) -> Dict[str, ZoneConfig]:
    """Load all study zones from config/madrid_zones.yaml, plus the ones on trial if they are enabled."""
    pilot_cfg = load_pilot_config()
    cfg_path = path or (CONFIG_DIR / "madrid_zones.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    if path is None and trial_zones_enabled():
        raw["zones"].update(yaml.safe_load((CONFIG_DIR / "trial_zones.yaml").read_text(encoding="utf-8"))["zones"])

    out: Dict[str, ZoneConfig] = {}
    for zid, z in raw["zones"].items():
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
        )
    return out


def trial_zones_for_web() -> List[Dict[str, Any]]:
    """What the map page needs to offer the comarcas on trial. Empty unless they are enabled."""
    if not trial_zones_enabled():
        return []
    raw = yaml.safe_load((CONFIG_DIR / "trial_zones.yaml").read_text(encoding="utf-8"))["zones"]
    out = []
    for zid, z in raw.items():
        b = z["bbox_wgs84"]
        out.append({
            "id": zid, "name": z["name"], "short_name": z["short_name"], "province": z["province"], "camera": z["camera"],
            "tile_bounds": [b["min_lon"], b["min_lat"], b["max_lon"], b["max_lat"]], "towns": z.get("towns", []),
        })
    return out

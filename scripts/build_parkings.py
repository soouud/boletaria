#!/usr/bin/env python3
"""Genera `config/parkings.json` con aparcamientos públicos reales en las 11 comarcas activas.

Combina:
  1. Aparcamientos públicos de OpenStreetMap (`amenity=parking`, excluyendo privados/clientes/subterráneos)
     dentro del bounding box de cada comarca activa (`config/madrid_zones.yaml`).
  2. Áreas recreativas y aparcamientos de puertos conocidos (`config/places.json` + `model/integrity.py`).
  3. Deduplicación espacial (< 120 m) priorizando los registros con nombre oficial.

Uso:
  PYTHONPATH=src python3 scripts/build_parkings.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request

from boletus_madrid.config import PROJECT_ROOT, load_zones_config
from boletus_madrid.model.integrity import TRAILHEAD_PARKINGS

OVERPASS_URLS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
OUT_PATH = PROJECT_ROOT / "config" / "parkings.json"
EXCLUDED_ACCESS = {"private", "no", "customers", "residents", "permit", "delivery", "agricultural"}
EXCLUDED_PARKING = {"underground", "multi-storey", "rooftop", "carports", "garages", "street_side", "lane"}


# Lo que OpenStreetMap llama aparcamiento y no sirve para quien va a por setas
NOT_FOR_ALL = re.compile(
    r"emergencia|obstaculiz|no aparcar|prohibid|privad|minusv|discapac|movilidad reducida|camion|autob[uú]s|autocar|autocaravana|"
    r"camping|evento|provisional|\bdia\b|mercadona|supermercado", re.I)
# El callejero oficial corta los nombres a 40 letras
FULL_NAMES = {
    "Area Recreativa de Miraflores de la Sier": "Área Recreativa de Miraflores de la Sierra",
    "Area Recreativa las Vueltas de la Barran": "Área Recreativa las Vueltas de la Barranca",
    "Area Recreativa la Tejera-Parque Avellan": "Área Recreativa la Tejera",
}


def tidy(parkings: list[dict]) -> list[dict]:
    """Quita los que no son para cualquiera y arregla los nombres."""
    out = []
    for p in parkings:
        name = FULL_NAMES.get(p["name"], p["name"])
        if NOT_FOR_ALL.search(name):
            continue
        name = re.sub(r"^Area\b", "Área", name).replace("Aparacmiento", "Aparcamiento").replace("Parquin ", "Parking ")
        out.append({**p, "name": name})
    return out


def _haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def _query_overpass_all(bboxes: list[tuple[float, float, float, float]]) -> list[dict]:
    parts = []
    for min_lat, min_lon, max_lat, max_lon in bboxes:
        b = f"{min_lat:.5f},{min_lon:.5f},{max_lat:.5f},{max_lon:.5f}"
        parts.append(f'  nwr["amenity"="parking"]({b});')
    query = "[out:json][timeout:60];\n(\n" + "\n".join(parts) + "\n);\nout center tags;"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_err = None
    for attempt in range(3):
        for url in OVERPASS_URLS:
            try:
                req = urllib.request.Request(
                    url,
                    data=data,
                    headers={"User-Agent": "Boletaria/1.0 (+https://boletaria.es)"},
                )
                with urllib.request.urlopen(req, timeout=70) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                return payload.get("elements") or []
            except Exception as exc:
                last_err = exc
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Overpass failed for combined query: {last_err}")


def main() -> None:
    zones = load_zones_config()
    active_zones = {zid: cfg for zid, cfg in zones.items() if not getattr(cfg, "hidden", False)}

    # Load IGN areas recreativas from places.json as fallback/named seeds
    rec_areas: list[dict] = []
    for fn in ("places.json", "places_added.json"):
        p = PROJECT_ROOT / "config" / fn
        if not p.exists():
            continue
        raw = json.loads(p.read_text(encoding="utf-8"))
        for row in raw.get("lugares", []):
            name = str(row.get("n") or "").strip()
            low = name.lower()
            if row.get("lon") is None or row.get("lat") is None:
                continue
            if "area recreativa" in low or "área recreativa" in low or "aparcamiento" in low:
                rec_areas.append(
                    {
                        "zone_id": row.get("z"),
                        "name": name,
                        "lon": round(float(row["lon"]), 5),
                        "lat": round(float(row["lat"]), 5),
                        "kind": "recreativa",
                        "source": "ign",
                    }
                )

    bboxes = [
        (float(cfg.bbox_wgs84.min_lat), float(cfg.bbox_wgs84.min_lon), float(cfg.bbox_wgs84.max_lat), float(cfg.bbox_wgs84.max_lon))
        for cfg in active_zones.values()
    ]
    all_osm_elements = _query_overpass_all(bboxes)
    print(f"Descargados {len(all_osm_elements)} elementos OSM totales en una sola consulta.", flush=True)

    all_parkings: list[dict] = []
    for zid, cfg in active_zones.items():
        b = cfg.bbox_wgs84
        min_lon, max_lon = float(b.min_lon), float(b.max_lon)
        min_lat, max_lat = float(b.min_lat), float(b.max_lat)
        candidates: list[dict] = []

        # 1) Curated trailhead parkings inside this zone bbox
        for name, lon, lat in TRAILHEAD_PARKINGS:
            if min_lon <= lon <= max_lon and min_lat <= lat <= max_lat:
                candidates.append(
                    {
                        "zone_id": zid,
                        "name": f"Aparcamiento {name}" if "aparc" not in name.lower() else name,
                        "lon": round(lon, 5),
                        "lat": round(lat, 5),
                        "kind": "trailhead",
                        "capacity": None,
                        "fee": "",
                        "source": "boletaria",
                        "priority": 3,
                    }
                )

        # 2) IGN recreational areas inside this zone
        for r in rec_areas:
            if r["zone_id"] == zid:
                candidates.append(
                    {
                        "zone_id": zid,
                        "name": r["name"],
                        "lon": r["lon"],
                        "lat": r["lat"],
                        "kind": "recreativa",
                        "capacity": None,
                        "fee": "",
                        "source": "ign",
                        "priority": 2,
                    }
                )

        # 3) OpenStreetMap public amenity=parking inside this zone
        osm_hits = 0
        for el in all_osm_elements:
            tags = el.get("tags") or {}
            access = str(tags.get("access") or "").strip().lower()
            ptype = str(tags.get("parking") or "").strip().lower()
            if access in EXCLUDED_ACCESS or ptype in EXCLUDED_PARKING:
                continue
            lon = el.get("lon") if el.get("lon") is not None else (el.get("center") or {}).get("lon")
            lat = el.get("lat") if el.get("lat") is not None else (el.get("center") or {}).get("lat")
            if lon is None or lat is None:
                continue
            lon_f, lat_f = float(lon), float(lat)
            if not (min_lon <= lon_f <= max_lon and min_lat <= lat_f <= max_lat):
                continue
            osm_hits += 1
            # `description` no es un nombre: ahí la gente avisa («no obstaculizar, es un acceso de emergencia»)
            if NOT_FOR_ALL.search(" ".join(str(tags.get(k) or "") for k in ("name", "description", "note", "operator"))):
                continue
            name = str(tags.get("name") or "").strip()
            cap_raw = str(tags.get("capacity") or "").strip()
            cap = int(cap_raw) if cap_raw.isdigit() else None
            fee = str(tags.get("fee") or "").strip().lower()
            candidates.append(
                {
                    "zone_id": zid,
                    "name": name or "Aparcamiento público",
                    "lon": round(lon_f, 5),
                    "lat": round(lat_f, 5),
                    "kind": "parking",
                    "capacity": cap,
                    "fee": fee if fee in ("yes", "no") else "",
                    "source": "osm",
                    "priority": 2 if name else 1,
                }
            )

        # Deduplicate within 120 m, keeping highest priority / named first
        candidates.sort(key=lambda c: (-c["priority"], c["name"] == "Aparcamiento público", c["name"]))
        kept: list[dict] = []
        for c in candidates:
            if any(_haversine_m(c["lon"], c["lat"], k["lon"], k["lat"]) < 120.0 for k in kept):
                continue
            entry = {
                "zone_id": c["zone_id"],
                "name": c["name"],
                "lon": c["lon"],
                "lat": c["lat"],
                "kind": c["kind"],
            }
            if c.get("capacity"):
                entry["capacity"] = c["capacity"]
            if c.get("fee"):
                entry["fee"] = c["fee"]
            kept.append(entry)

        print(f"  {zid}: {osm_hits} OSM raw -> {len(kept)} parkings deduplicados", flush=True)
        all_parkings.extend(kept)

    all_parkings = tidy(all_parkings)
    out = {
        "attribution": "Aparcamientos: © Colaboradores de OpenStreetMap (ODbL) e IGN España",
        "generated_at": time.strftime("%Y-%m-%d"),
        "count": len(all_parkings),
        "parkings": all_parkings,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Guardado {OUT_PATH} ({len(all_parkings)} aparcamientos en {len(active_zones)} comarcas).")


if __name__ == "__main__":
    main()

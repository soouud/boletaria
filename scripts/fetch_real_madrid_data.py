#!/usr/bin/env python3
"""Download real official IGN MDT (WCS 1.0.0), MITECO MFE25 Madrid Shapefile, and GBIF Boletus records."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlencode
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.pilot_data import build_pilot_grid

IGN_WCS_URL = "https://servicios.idee.es/wcs-inspire/mdt"
MFE25_PAGE_URL = "https://www.miteco.gob.es/es/cartografia-y-sig/ide/descargas/biodiversidad/mfe_madrid.html"
IDEM_WFS_URL = "https://idem.comunidad.madrid/geoidem/wfs"
GBIF_SEARCH_URL = "https://api.gbif.org/v1/occurrence/search"


def _curl_get(url: str, params: dict = None, out_path: Path = None, timeout: int = 120) -> bytes:
    """Use native macOS /usr/bin/curl so TLS verifies against the macOS System Keychain."""
    full_url = f"{url}?{urlencode(params)}" if params else url
    cmd = ["/usr/bin/curl", "-fsSL", "--max-time", str(timeout), "-A", "Boletaria/1.0"]
    if out_path is not None:
        cmd.extend(["-o", str(out_path), full_url])
        subprocess.run(cmd, check=True)
        return out_path.read_bytes()
    cmd.append(full_url)
    res = subprocess.run(cmd, check=True, stdout=subprocess.PIPE)
    return res.stdout


def download_ign_mdt_zones() -> None:
    zones = load_zones_config()
    raw_dir = DATA_DIR / "raw" / "ign_mdt"
    raw_dir.mkdir(parents=True, exist_ok=True)

    for zid, zcfg in zones.items():
        grid = build_pilot_grid(zcfg)
        out_tif = raw_dir / f"{zid}_mdt.tif"
        if out_tif.exists() and out_tif.stat().st_size > 10000:
            print(f"[IGN MDT] {zid}: ya existe ({out_tif.stat().st_size // 1024} KB)")
            continue

        downloaded = False
        for cov in ("Elevacion25830_5", "Elevacion25830_25"):
            params = {
                "SERVICE": "WCS",
                "VERSION": "1.0.0",
                "REQUEST": "GetCoverage",
                "COVERAGE": cov,
                "CRS": "EPSG:25830",
                "BBOX": f"{grid.min_x},{grid.min_y},{grid.max_x},{grid.max_y}",
                "WIDTH": str(grid.width),
                "HEIGHT": str(grid.height),
                "FORMAT": "GEOTIFFINT16",
                "INTERPOLATION": "bilinear",
            }
            print(f"[IGN MDT] Descargando {zid} ({grid.width}x{grid.height}) via {cov}...")
            try:
                data = _curl_get(IGN_WCS_URL, params=params, timeout=60)
                if len(data) > 5000 and data[:4] in (b"II*\x00", b"MM\x00*"):
                    out_tif.write_bytes(data)
                    print(f"  -> OK ({len(data) // 1024} KB) en {out_tif}")
                    downloaded = True
                    break
                else:
                    print(f"  -> {cov} respuesta no-GeoTIFF: {data[:160]!r}")
            except subprocess.CalledProcessError as exc:
                print(f"  -> {cov} falló: {exc}")
        if not downloaded:
            print(f"  -> ERROR: no se pudo descargar MDT para {zid}")


def download_mfe25_madrid() -> None:
    out_dir = DATA_DIR / "raw" / "mfe25_madrid"
    out_dir.mkdir(parents=True, exist_ok=True)
    existing_shps = list(out_dir.rglob("*.shp"))
    if existing_shps:
        print(f"[MFE25] Shapefile ya disponible: {existing_shps[0]}")
        return

    print(f"[MFE25] Consultando enlace oficial en {MFE25_PAGE_URL}...")
    html = _curl_get(MFE25_PAGE_URL, timeout=45).decode("utf-8", errors="ignore")

    matches = re.findall(r'href=["\']([^"\']+mfe_madrid\.zip[^"\']*)["\']', html, flags=re.IGNORECASE)
    if not matches:
        matches = [
            m for m in re.findall(r'href=["\']([^"\']+\.zip)["\']', html, flags=re.IGNORECASE)
            if "lyr" not in m.lower()
        ]
    if not matches:
        zip_url = "https://gis.miteco.gob.es/descargas/app/DescargaFichero?f=mfe_madrid.zip"
    else:
        zip_url = matches[0]
        if zip_url.startswith("/"):
            zip_url = "https://www.miteco.gob.es" + zip_url
    print(f"[MFE25] Descargando {zip_url} ...")

    zip_path = out_dir / "mfe25_madrid.zip"
    _curl_get(zip_url, out_path=zip_path, timeout=240)
    print(f"[MFE25] Descargado {zip_path.stat().st_size / (1024 * 1024):.1f} MB. Extrayendo...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_dir)
    shps = list(out_dir.rglob("*.shp"))
    print(f"[MFE25] Extraído OK. Shapefiles encontrados: {[p.name for p in shps]}")


def download_idem_madrid_layers() -> None:
    """Download official Comunidad de Madrid IDEM WFS layers (EPSG:25830, CC BY 4.0):
    - Mapa de Terreno Forestal (MFE25-IFN4 + 2024 PNOA LiDAR FCC)
    - Litologia 1:50.000 (siliceous vs calcareous bedrock)
    - Parque Nacional Sierra de Guadarrama 1:10.000
    - Montes del Catalogo de Utilidad Publica (MUP)
    """
    zones = load_zones_config()
    forest_dir = DATA_DIR / "raw" / "idem_forest"
    lito_dir = DATA_DIR / "raw" / "idem_lithology"
    legal_dir = DATA_DIR / "raw" / "idem_legal"
    for d in (forest_dir, lito_dir, legal_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Legal layers (full Comunidad de Madrid — small, ~2 and ~208 features)
    legal_targets = [
        ("pn_guadarrama.geojson", "LugaresProtegidos:IDEM_MA_PN_GUADARRAMA_CM"),
        ("montes_up.geojson", "Zonas:IDEM_MA_MONTES_UP"),
    ]
    for fname, tname in legal_targets:
        out_p = legal_dir / fname
        if out_p.exists() and out_p.stat().st_size > 1000:
            print(f"[IDEM Legal] {fname}: ya existe ({out_p.stat().st_size // 1024} KB)")
            continue
        params = {
            "SERVICE": "WFS",
            "VERSION": "2.0.0",
            "REQUEST": "GetFeature",
            "TYPENAMES": tname,
            "OUTPUTFORMAT": "application/json",
        }
        print(f"[IDEM Legal] Descargando {tname}...")
        _curl_get(IDEM_WFS_URL, params=params, out_path=out_p, timeout=90)
        print(f"  -> OK ({out_p.stat().st_size // 1024} KB)")

    # 2. Per-zone Forest (MFE25-IFN4 + LiDAR 2024 FCC) and Lithology 1:50.000
    for zid, zcfg in zones.items():
        grid = build_pilot_grid(zcfg)
        bbox_str = f"{grid.min_x},{grid.min_y},{grid.max_x},{grid.max_y},urn:ogc:def:crs:EPSG::25830"

        f_out = forest_dir / f"{zid}_mtforest.geojson"
        if not (f_out.exists() and f_out.stat().st_size > 1000):
            params = {
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": "UsoDelSuelo:IDEM_MA_MTFOREST_MADRID",
                "BBOX": bbox_str,
                "OUTPUTFORMAT": "application/json",
            }
            print(f"[IDEM Forest] Descargando MFE/Terreno Forestal (LiDAR 2024) para {zid}...")
            _curl_get(IDEM_WFS_URL, params=params, out_path=f_out, timeout=120)
            n_feat = len(json.loads(f_out.read_text(encoding="utf-8")).get("features", []))
            print(f"  -> OK ({f_out.stat().st_size // 1024} KB, {n_feat} teselas)")
        else:
            print(f"[IDEM Forest] {zid}: ya existe ({f_out.stat().st_size // 1024} KB)")

        l_out = lito_dir / f"{zid}_litologia.geojson"
        if not (l_out.exists() and l_out.stat().st_size > 1000):
            params = {
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": "Geologia:IDEM_MA_LITOLOGIA_50M",
                "BBOX": bbox_str,
                "OUTPUTFORMAT": "application/json",
            }
            print(f"[IDEM Lito] Descargando Litologia 1:50k para {zid}...")
            _curl_get(IDEM_WFS_URL, params=params, out_path=l_out, timeout=90)
            n_feat = len(json.loads(l_out.read_text(encoding="utf-8")).get("features", []))
            print(f"  -> OK ({l_out.stat().st_size // 1024} KB, {n_feat} poligonos)")
        else:
            print(f"[IDEM Lito] {zid}: ya existe ({l_out.stat().st_size // 1024} KB)")


def download_gbif_madrid() -> None:
    out_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    species_map = {
        "edulis": "Boletus edulis",
        "pinophilus": "Boletus pinophilus",
        "aereus": "Boletus aereus",
        "reticulatus": "Boletus reticulatus",
    }
    all_recs = []
    for sp_key, sci_name in species_map.items():
        offset = 0
        sp_recs = []
        while offset < 900:
            params = {
                "scientificName": sci_name,
                "country": "ES",
                "decimalLatitude": "40.05,41.20",
                "decimalLongitude": "-4.60,-3.10",
                "hasCoordinate": "true",
                "year": "2010,2026",
                "limit": 300,
                "offset": offset,
            }
            raw = _curl_get(GBIF_SEARCH_URL, params=params, timeout=30)
            payload = json.loads(raw.decode("utf-8"))
            batch = payload.get("results", [])
            if not batch:
                break
            for rec in batch:
                ev = str(rec.get("eventDate") or "")[:10]
                if len(ev) != 10 or ev.count("-") != 2:
                    continue
                unc = rec.get("coordinateUncertaintyInMeters")
                if unc is not None and float(unc) > 2000.0:
                    continue
                sp_recs.append({
                    "gbifID": rec.get("gbifID"),
                    "species_key": sp_key,
                    "scientificName": sci_name,
                    "lat": float(rec["decimalLatitude"]),
                    "lon": float(rec["decimalLongitude"]),
                    "eventDate": ev,
                    "uncertainty_m": unc,
                    "datasetName": rec.get("datasetName") or rec.get("institutionCode") or "GBIF",
                })
            if payload.get("endOfRecords") or len(batch) < 300:
                break
            offset += 300
        print(f"[GBIF Madrid] {sci_name}: {len(sp_recs)} registros válidos con fecha exacta y GPS")
        all_recs.extend(sp_recs)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_recs, f, indent=2)
    print(f"[GBIF Madrid] Guardados {len(all_recs)} registros totales en {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch real Madrid IGN MDT, MFE25, and GBIF data.")
    parser.add_argument("--mdt", action="store_true")
    parser.add_argument("--mfe25", action="store_true")
    parser.add_argument("--idem", action="store_true")
    parser.add_argument("--gbif", action="store_true")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if args.all or args.mdt:
        download_ign_mdt_zones()
    if args.all or args.idem:
        download_idem_madrid_layers()
    if args.mfe25:
        download_mfe25_madrid()
    if args.all or args.gbif:
        download_gbif_madrid()


if __name__ == "__main__":
    main()

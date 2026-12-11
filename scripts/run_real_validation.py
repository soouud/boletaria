#!/usr/bin/env python3
"""Rebuild Madrid zones with real IGN MDT + MFE25 (when present) and run experimental GBIF + ERA5 validation."""

import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Dict, List
from urllib.parse import urlencode
import numpy as np
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from boletus_madrid.config import DATA_DIR, load_species_profiles, load_zones_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import (
    build_pilot_grid,
    synthesize_zone_dem,
    synthesize_zone_eco_legal,
)
from boletus_madrid.geo.solar import compute_daily_solar_radiation
from boletus_madrid.geo.terrain import compute_all_terrain
from boletus_madrid.geo.vector_ingest import (
    ingest_idem_legal_layers,
    ingest_idem_lithology_geojson,
    ingest_idem_mtforest_geojson,
    ingest_mfe25_shapefile,
)
from boletus_madrid.model.calibration import compute_roc_auc
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.model.suitability import compute_dynamic_fruiting, compute_static_habitat
from boletus_madrid.weather.downscale import downscale_microclimate
from boletus_madrid.weather.open_meteo import DailyWeatherSeries, _parse_open_meteo_payload


def rebuild_zones_with_real_layers() -> Dict[str, Dict[str, object]]:
    """Rebuild all 4 zones with real IGN MDT05 + IDEM MFE/LiDAR-2024 + IDEM Lithology + IDEM Legal."""
    zones_cfg = load_zones_config()
    mdt_dir = DATA_DIR / "raw" / "ign_mdt"
    idem_forest_dir = DATA_DIR / "raw" / "idem_forest"
    idem_lito_dir = DATA_DIR / "raw" / "idem_lithology"
    idem_legal_dir = DATA_DIR / "raw" / "idem_legal"
    pn_path = idem_legal_dir / "pn_guadarrama.geojson"
    mup_path = idem_legal_dir / "montes_up.geojson"

    mfe_dir = DATA_DIR / "raw" / "mfe25_madrid"
    mfe_shps = list(mfe_dir.rglob("*.shp")) if mfe_dir.exists() else []
    mfe_shp = max(mfe_shps, key=lambda p: p.stat().st_size) if mfe_shps else None

    status: Dict[str, Dict[str, object]] = {}
    for zid, zcfg in zones_cfg.items():
        t0 = time.perf_counter()
        grid = build_pilot_grid(zcfg)
        mdt_path = mdt_dir / f"{zid}_mdt.tif"
        used_real_mdt = False
        used_real_forest = False
        used_real_lito = False
        used_real_legal = False

        if mdt_path.exists():
            dem_raw = tifffile.imread(str(mdt_path)).astype(np.float32)
            valid_mask = (dem_raw > 100.0) & (dem_raw < 3000.0)
            if dem_raw.shape == (grid.height, grid.width) and np.mean(valid_mask) > 0.8:
                med = float(np.median(dem_raw[valid_mask]))
                dem = np.where(valid_mask, dem_raw, med).astype(np.float32)
                used_real_mdt = True
            else:
                print(f"[{zid}] Aviso: shape/valores de MDT {dem_raw.shape} no coinciden con {grid.height}x{grid.width}")
                dem = synthesize_zone_dem(zid, grid)
        else:
            dem = synthesize_zone_dem(zid, grid)

        terrain = compute_all_terrain(dem, grid.resolution_m)
        eco_legal = synthesize_zone_eco_legal(zid, grid, dem, terrain)

        in_madrid = None
        is_water = np.zeros((grid.height, grid.width), dtype=bool)
        lito_path = idem_lito_dir / f"{zid}_litologia.geojson"
        if lito_path.exists():
            ph_real, sand_real, water_real, in_madrid = ingest_idem_lithology_geojson(lito_path, grid, coords_are_wgs84=False)
            valid_ph = ~np.isnan(ph_real)
            if np.any(valid_ph):
                eco_legal["soil_ph"] = np.where(valid_ph, ph_real, eco_legal["soil_ph"]).astype(np.float32)
                eco_legal["soil_sand_pct"] = np.where(valid_ph, sand_real, eco_legal["soil_sand_pct"]).astype(np.float32)
                is_water = water_real
                used_real_lito = True

        forest_path = idem_forest_dir / f"{zid}_mtforest.geojson"
        if forest_path.exists():
            host_real, fcc_real, f_cov = ingest_idem_mtforest_geojson(forest_path, grid, coords_are_wgs84=False)
            if np.any(f_cov):
                if in_madrid is not None:
                    # Inside Madrid: use real IDEM forest polygons directly (uncovered Madrid pixels = non-forest 0)
                    # Outside Madrid (Segovia/Avila border sliver): retain fallback elevation estimate
                    eco_legal["host_id"] = np.where(in_madrid, host_real, eco_legal["host_id"]).astype(np.float32)
                    eco_legal["fcc_pct"] = np.where(in_madrid, fcc_real, eco_legal["fcc_pct"]).astype(np.float32)
                else:
                    eco_legal["host_id"] = host_real.astype(np.float32)
                    eco_legal["fcc_pct"] = fcc_real.astype(np.float32)
                used_real_forest = True
        elif mfe_shp is not None:
            host_real, fcc_real = ingest_mfe25_shapefile(mfe_shp, grid, coords_are_wgs84=False)
            if np.any(host_real > 0):
                eco_legal["host_id"] = host_real
                used_real_forest = True
            if fcc_real is not None:
                valid_fcc = ~np.isnan(fcc_real)
                if np.any(valid_fcc):
                    eco_legal["fcc_pct"] = np.where(valid_fcc, fcc_real, eco_legal["fcc_pct"]).astype(np.float32)

        # Force reservoirs/water bodies to non-forest
        if np.any(is_water):
            eco_legal["host_id"][is_water] = 0.0
            eco_legal["fcc_pct"][is_water] = 0.0

        if pn_path.exists() or mup_path.exists():
            eco_legal["legal_zone"] = ingest_idem_legal_layers(
                pn_path if pn_path.exists() else None,
                mup_path if mup_path.exists() else None,
                grid,
                eco_legal["legal_zone"],
                in_madrid_mask=in_madrid,
            )
            used_real_legal = True

        lat_center = 0.5 * (zcfg.bbox_wgs84.min_lat + zcfg.bbox_wgs84.max_lat)
        solar_layers = {}
        for key, doy in zcfg.solar_reference_days.items():
            solar_layers[f"solar_{key}"] = compute_daily_solar_radiation(
                dem,
                terrain["slope_rad"],
                terrain["aspect_rad"],
                grid.resolution_m,
                doy=doy,
                lat_deg=lat_center,
                step_hours=1.5,
            )

        layers = {"dem": dem}
        layers.update({k: v.astype(np.float32) for k, v in terrain.items()})
        layers.update(eco_legal)
        layers.update(solar_layers)

        out_dir = DATA_DIR / "zones" / zid
        save_raster_stack(out_dir, grid, layers)
        dt = time.perf_counter() - t0
        pct_host = float(np.mean(eco_legal["host_id"] > 0) * 100.0)
        pct_madrid = float(np.mean(in_madrid) * 100.0) if in_madrid is not None else 0.0
        pct_pn = float(np.mean(eco_legal["legal_zone"] == 0) * 100.0)
        status[zid] = {
            "real_mdt": used_real_mdt,
            "real_forest_idem_mfe": used_real_forest,
            "real_lithology": used_real_lito,
            "real_legal": used_real_legal,
            "elev_min_m": round(float(dem.min()), 1),
            "elev_max_m": round(float(dem.max()), 1),
            "pct_host_forest": round(pct_host, 1),
            "pct_in_madrid": round(pct_madrid, 1),
            "pct_parque_nacional": round(pct_pn, 1),
        }
        print(
            f"[{zid}] Reconstruida en {dt:.2f}s | MDT05={used_real_mdt} "
            f"({dem.min():.0f}-{dem.max():.0f}m) | MFE/LiDAR24={used_real_forest} ({pct_host:.1f}% bosque huesped) "
            f"| Lito={used_real_lito} ({pct_madrid:.0f}% Madrid) | Legal={used_real_legal} ({pct_pn:.1f}% PN)"
        )
    return status


def fetch_era5_year(lat: float, lon: float, year: int) -> DailyWeatherSeries:
    """Download and cache a full calendar year of ERA5-Land daily weather + soil from Open-Meteo Archive."""
    cdir = DATA_DIR / "weather_cache" / "era5_yearly"
    cdir.mkdir(parents=True, exist_ok=True)
    cfile = cdir / f"era5_{lat:.2f}_{lon:.2f}_{year}.json"
    if cfile.exists():
        payload = json.loads(cfile.read_text(encoding="utf-8"))
        return _parse_open_meteo_payload(payload, 1300.0, source="era5-cache")

    end_d = min(date(year, 12, 31), date.today() - timedelta(days=5))
    start_d = date(year, 1, 1)
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": round(lat, 3),
        "longitude": round(lon, 3),
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "daily": "temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration,wind_speed_10m_max",
        "hourly": "soil_temperature_0_to_7cm,soil_moisture_0_to_7cm",
        "timezone": "Europe/Madrid",
    }
    full_url = f"{url}?{urlencode(params)}"
    res = subprocess.run(
        ["/usr/bin/curl", "-fsSL", "--max-time", "45", full_url],
        check=True,
        stdout=subprocess.PIPE,
    )
    payload = json.loads(res.stdout.decode("utf-8"))
    cfile.write_text(json.dumps(payload), encoding="utf-8")
    return _parse_open_meteo_payload(payload, 1300.0, source="era5-live")


def fetch_required_era5_for_gbif() -> int:
    """Download only the unique yearly ERA5-Land archives needed for in-zone GBIF sightings."""
    gbif_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
    if not gbif_path.exists():
        raise SystemExit(f"Falta {gbif_path}.")
    records = json.loads(gbif_path.read_text(encoding="utf-8"))
    engine = MultiZoneEngine()
    needed = set()
    for rec in records:
        year = int(rec["eventDate"][:4])
        if year < 2010 or year > 2026:
            continue
        insp = engine.inspect_point(rec["lon"], rec["lat"], species=rec["species_key"], target_date="2026-10-18", scenario="autumn_bloom")
        if insp.get("in_bounds"):
            zid = insp["zone_id"]
            b = engine.engines[zid].cfg.bbox_wgs84
            lat_c = round(0.5 * (b.min_lat + b.max_lat), 2)
            lon_c = round(0.5 * (b.min_lon + b.max_lon), 2)
        else:
            lat_c = round(rec["lat"] * 4.0) / 4.0
            lon_c = round(rec["lon"] * 4.0) / 4.0
        needed.add((lat_c, lon_c, year))

    ok = 0
    for lat_c, lon_c, year in sorted(needed):
        try:
            fetch_era5_year(lat_c, lon_c, year)
            ok += 1
        except Exception as exc:
            print(f"  [ERA5 error {lat_c},{lon_c},{year}]: {exc}")
    print(f"[ERA5] Descargados/cacheados {ok}/{len(needed)} archivos anuales.")
    return ok


def run_experimental_benchmark() -> Dict:
    gbif_path = DATA_DIR / "validation" / "gbif_boletus_madrid_all.json"
    if not gbif_path.exists():
        raise SystemExit(f"Falta {gbif_path}. Ejecuta primero scripts/fetch_real_madrid_data.py --gbif")

    records = json.loads(gbif_path.read_text(encoding="utf-8"))
    engine = MultiZoneEngine()
    profiles = load_species_profiles()
    rng = np.random.default_rng(42)

    # Deduplicate same (species, rounded coords ~100m, date) to avoid counting same mushroom multiple times
    seen = set()
    clean_recs = []
    for r in records:
        k = (r["species_key"], round(r["lat"], 3), round(r["lon"], 3), r["eventDate"])
        if k not in seen:
            seen.add(k)
            clean_recs.append(r)

    era5_cache: Dict[tuple, DailyWeatherSeries] = {}

    spatial_pos = []
    spatial_pos_150m = []
    spatial_bg = []
    temp_year_pos = []
    temp_year_bg = []
    temp_autumn_pos = []
    temp_autumn_bg = []
    all_mad_temp_year_pos = []
    all_mad_temp_year_bg = []
    all_mad_temp_aut_pos = []
    all_mad_temp_aut_bg = []
    full_pos = []
    full_pos_150m = []
    full_bg = []
    per_species_spatial: Dict[str, List[float]] = {}
    per_species_spatial_bg: Dict[str, List[float]] = {}
    per_species_temp_pos: Dict[str, List[float]] = {}
    per_species_temp_bg: Dict[str, List[float]] = {}
    fn_factors = Counter()
    in_zone_by_sp = Counter()
    total_by_sp = Counter()
    eval_all_madrid_count = 0

    for rec in clean_recs:
        sp = rec["species_key"]
        total_by_sp[sp] += 1
        d_str = rec["eventDate"]
        year = int(d_str[:4])
        if year < 2010 or year > 2026:
            continue

        insp = engine.inspect_point(rec["lon"], rec["lat"], species=sp, target_date=d_str, scenario="autumn_bloom")
        in_z = bool(insp.get("in_bounds"))
        if in_z:
            zid = insp["zone_id"]
            in_zone_by_sp[sp] += 1
            z_eng = engine.engines[zid]
            b = z_eng.cfg.bbox_wgs84
            lat_c = round(0.5 * (b.min_lat + b.max_lat), 2)
            lon_c = round(0.5 * (b.min_lon + b.max_lon), 2)
        else:
            zid = None
            lat_c = round(rec["lat"] * 4.0) / 4.0
            lon_c = round(rec["lon"] * 4.0) / 4.0

        if (lat_c, lon_c, year) not in era5_cache:
            try:
                era5_cache[(lat_c, lon_c, year)] = fetch_era5_year(lat_c, lon_c, year)
            except Exception as exc:
                print(f"  [ERA5 skip {lat_c},{lon_c},{year}]: {exc}")
                continue

        yr_series = era5_cache[(lat_c, lon_c, year)]
        if d_str not in yr_series.dates:
            continue
        idx = yr_series.dates.index(d_str)
        if idx < 25:
            continue

        def _slice_series(end_i: int) -> DailyWeatherSeries:
            s_i = max(0, end_i - 28)
            return DailyWeatherSeries(
                dates=yr_series.dates[s_i : end_i + 1],
                precip_mm=yr_series.precip_mm[s_i : end_i + 1],
                temp_2m_c=yr_series.temp_2m_c[s_i : end_i + 1],
                soil_temp_c=yr_series.soil_temp_c[s_i : end_i + 1],
                soil_moisture=yr_series.soil_moisture[s_i : end_i + 1],
                wind_kmh=yr_series.wind_kmh[s_i : end_i + 1],
                et0_mm=yr_series.et0_mm[s_i : end_i + 1],
                ref_elevation_m=yr_series.ref_elevation_m,
                source=yr_series.source,
            )

        prof = profiles[sp]
        month_num = int(d_str[5:7])
        solar_key = "solar_early_autumn" if month_num <= 9 else ("solar_late_autumn" if month_num >= 11 else "solar_mid_autumn")

        if in_z and zid is not None:
            z_eng = engine.engines[zid]
            from boletus_madrid.geo.crs import wgs84_to_utm30n
            ux, uy = wgs84_to_utm30n(rec["lon"], rec["lat"])
            rf, cf = z_eng.grid.xy_to_rowcol(float(ux), float(uy))
            ri, ci = int(np.rint(rf)), int(np.rint(cf))

            # 1. Spatial static habitat score (exact 50m cell + 3x3 150m neighborhood for GPS uncertainty)
            st_res = compute_static_habitat(z_eng.static, prof, season_solar_key=solar_key)
            st_hab = st_res["static_habitat"]
            h_pos = float(st_hab[ri, ci])
            r0, r1 = max(0, ri - 1), min(st_hab.shape[0], ri + 2)
            c0, c1 = max(0, ci - 1), min(st_hab.shape[1], ci + 2)
            h_pos_150m = float(np.max(st_hab[r0:r1, c0:c1]))
            spatial_pos.append(h_pos)
            spatial_pos_150m.append(h_pos_150m)
            per_species_spatial.setdefault(sp, []).append(h_pos_150m)

            rr = rng.integers(0, st_hab.shape[0], size=15)
            cc = rng.integers(0, st_hab.shape[1], size=15)
            bg_vals = st_hab[rr, cc].astype(float).tolist()
            spatial_bg.extend(bg_vals)
            per_species_spatial_bg.setdefault(sp, []).extend(bg_vals)

            # 2. Full coupled model on real sighting date with real ERA5 weather
            sub = _slice_series(idx)
            micro = downscale_microclimate(z_eng.static, sub, solar_key=solar_key)
            dyn = compute_dynamic_fruiting(st_hab, micro, prof)
            f_pos = float(dyn["dynamic_fruiting"][ri, ci])
            tot_pos = float(dyn["final_suitability"][ri, ci])
            tot_pos_150m = float(np.max(dyn["final_suitability"][r0:r1, c0:c1]))
            temp_year_pos.append(f_pos)
            all_mad_temp_year_pos.append(f_pos)
            per_species_temp_pos.setdefault(sp, []).append(f_pos)
            full_pos.append(tot_pos)
            full_pos_150m.append(tot_pos_150m)
            full_bg.extend(dyn["final_suitability"][rr, cc].astype(float).tolist())
            eval_all_madrid_count += 1

            if tot_pos_150m < 0.25:
                sub_tot = dyn["final_suitability"][r0:r1, c0:c1]
                bi, bj = np.unravel_index(int(np.argmax(sub_tot)), sub_tot.shape)
                bri, bci = r0 + int(bi), c0 + int(bj)
                factors = {
                    "Huésped vegetal (MFE/IDEM)": float(st_res["host_score"][bri, bci]),
                    "Altitud (MDT05)": float(st_res["elev_score"][bri, bci]),
                    "Cobertura copas FCC (LiDAR 2024)": float(st_res["fcc_score"][bri, bci]),
                    "pH / Litología (IDEM)": float(st_res["ph_score"][bri, bci]),
                    "Temperatura suelo (ERA5)": float(dyn["temp_score"][bri, bci]),
                    "Humedad edáfica (ERA5)": float(dyn["moisture_score"][bri, bci]),
                    "Lluvia API-25 (ERA5)": float(dyn["api_score"][bri, bci]),
                    "Choque térmico (ERA5)": float(dyn["shock_score"][bri, bci]),
                }
                fn_factors[min(factors, key=factors.get)] += 1

            # 3. Temporal control dates (same exact pixel! 8 random dates across year + 6 in Sept-Nov)
            for ci_day in rng.integers(26, len(yr_series.dates), size=8):
                m_c = downscale_microclimate(z_eng.static, _slice_series(int(ci_day)), solar_key="solar_mid_autumn")
                d_c = compute_dynamic_fruiting(st_hab, m_c, prof)
                val_c = float(d_c["dynamic_fruiting"][ri, ci])
                temp_year_bg.append(val_c)
                all_mad_temp_year_bg.append(val_c)
                per_species_temp_bg.setdefault(sp, []).append(val_c)

            if 9 <= month_num <= 12:
                temp_autumn_pos.append(f_pos)
                all_mad_temp_aut_pos.append(f_pos)
                aut_lo = min(244, len(yr_series.dates) - 2)
                aut_hi = min(334, len(yr_series.dates) - 1)
                if aut_hi > aut_lo + 5:
                    for ci_day in rng.integers(aut_lo, aut_hi, size=6):
                        m_c = downscale_microclimate(z_eng.static, _slice_series(int(ci_day)), solar_key="solar_mid_autumn")
                        d_c = compute_dynamic_fruiting(st_hab, m_c, prof)
                        val_a = float(d_c["dynamic_fruiting"][ri, ci])
                        temp_autumn_bg.append(val_a)
                        all_mad_temp_aut_bg.append(val_a)
        else:
            # Out-of-zone Madrid sighting: evaluate exact dynamic meteorological model at ERA5 elevation (1x1 cell)
            pt_static = {
                "dem": np.array([[yr_series.ref_elevation_m]], dtype=np.float32),
                "twi": np.array([[8.5]], dtype=np.float32),
                "fcc_pct": np.array([[65.0]], dtype=np.float32),
                "wind_exposure": np.array([[0.5]], dtype=np.float32),
                "soil_sand_pct": np.array([[58.0]], dtype=np.float32),
                "solar_early_autumn": np.array([[3.8]], dtype=np.float32),
                "solar_mid_autumn": np.array([[2.6]], dtype=np.float32),
                "solar_late_autumn": np.array([[1.8]], dtype=np.float32),
            }
            ones = np.ones((1, 1), dtype=np.float32)
            micro = downscale_microclimate(pt_static, _slice_series(idx), solar_key=solar_key)
            dyn = compute_dynamic_fruiting(ones, micro, prof)
            f_pos = float(dyn["dynamic_fruiting"][0, 0])
            all_mad_temp_year_pos.append(f_pos)
            per_species_temp_pos.setdefault(sp, []).append(f_pos)
            eval_all_madrid_count += 1

            for ci_day in rng.integers(26, len(yr_series.dates), size=8):
                m_c = downscale_microclimate(pt_static, _slice_series(int(ci_day)), solar_key="solar_mid_autumn")
                d_c = compute_dynamic_fruiting(ones, m_c, prof)
                val_c = float(d_c["dynamic_fruiting"][0, 0])
                all_mad_temp_year_bg.append(val_c)
                per_species_temp_bg.setdefault(sp, []).append(val_c)

            if 9 <= month_num <= 12:
                all_mad_temp_aut_pos.append(f_pos)
                aut_lo = min(244, len(yr_series.dates) - 2)
                aut_hi = min(334, len(yr_series.dates) - 1)
                if aut_hi > aut_lo + 5:
                    for ci_day in rng.integers(aut_lo, aut_hi, size=6):
                        m_c = downscale_microclimate(pt_static, _slice_series(int(ci_day)), solar_key="solar_mid_autumn")
                        d_c = compute_dynamic_fruiting(ones, m_c, prof)
                        all_mad_temp_aut_bg.append(float(d_c["dynamic_fruiting"][0, 0]))

    per_sp_summary = {}
    for sp in ("edulis", "pinophilus", "aereus", "reticulatus"):
        sp_s = per_species_spatial.get(sp, [])
        sp_sbg = per_species_spatial_bg.get(sp, [])
        sp_t = per_species_temp_pos.get(sp, [])
        sp_tbg = per_species_temp_bg.get(sp, [])
        per_sp_summary[sp] = {
            "n_in_zones": len(sp_s),
            "n_all_madrid": len(sp_t),
            "spatial_150m_roc_auc": round(compute_roc_auc(sp_s, sp_sbg), 3) if len(sp_s) >= 3 else None,
            "temporal_year_roc_auc": round(compute_roc_auc(sp_t, sp_tbg), 3) if len(sp_t) >= 3 else None,
            "mean_fruiting_presence_pct": round(float(np.mean(sp_t)) * 100.0, 1) if sp_t else None,
            "mean_fruiting_ctrl_pct": round(float(np.mean(sp_tbg)) * 100.0, 1) if sp_tbg else None,
        }

    report = {
        "total_gbif_madrid_dedup": len(clean_recs),
        "evaluated_all_madrid_2010_2026": eval_all_madrid_count,
        "evaluated_in_4_zones": len(spatial_pos),
        "total_by_species": dict(total_by_sp),
        "in_4_zones_by_species": dict(in_zone_by_sp),
        "metrics_in_4_zones": {
            "spatial_habitat_exact50m_roc_auc": round(compute_roc_auc(spatial_pos, spatial_bg), 3) if spatial_pos else None,
            "spatial_habitat_150m_roc_auc": round(compute_roc_auc(spatial_pos_150m, spatial_bg), 3) if spatial_pos_150m else None,
            "spatial_mean_presence_exact50m_pct": round(float(np.mean(spatial_pos)) * 100.0, 1) if spatial_pos else None,
            "spatial_mean_presence_150m_pct": round(float(np.mean(spatial_pos_150m)) * 100.0, 1) if spatial_pos_150m else None,
            "spatial_mean_background_pct": round(float(np.mean(spatial_bg)) * 100.0, 1) if spatial_bg else None,
            "temporal_full_year_roc_auc": round(compute_roc_auc(temp_year_pos, temp_year_bg), 3) if temp_year_pos else None,
            "temporal_autumn_only_roc_auc": round(compute_roc_auc(temp_autumn_pos, temp_autumn_bg), 3) if temp_autumn_pos else None,
            "temporal_mean_fruiting_presence_pct": round(float(np.mean(temp_year_pos)) * 100.0, 1) if temp_year_pos else None,
            "temporal_mean_fruiting_year_ctrl_pct": round(float(np.mean(temp_year_bg)) * 100.0, 1) if temp_year_bg else None,
            "coupled_full_model_exact50m_roc_auc": round(compute_roc_auc(full_pos, full_bg), 3) if full_pos else None,
            "coupled_full_model_150m_roc_auc": round(compute_roc_auc(full_pos_150m, full_bg), 3) if full_pos_150m else None,
            "coupled_mean_presence_exact50m_pct": round(float(np.mean(full_pos)) * 100.0, 1) if full_pos else None,
            "coupled_mean_presence_150m_pct": round(float(np.mean(full_pos_150m)) * 100.0, 1) if full_pos_150m else None,
            "coupled_mean_background_pct": round(float(np.mean(full_bg)) * 100.0, 1) if full_bg else None,
        },
        "metrics_all_madrid_temporal": {
            "n_sightings": len(all_mad_temp_year_pos),
            "temporal_full_year_roc_auc": round(compute_roc_auc(all_mad_temp_year_pos, all_mad_temp_year_bg), 3) if all_mad_temp_year_pos else None,
            "temporal_autumn_only_roc_auc": round(compute_roc_auc(all_mad_temp_aut_pos, all_mad_temp_aut_bg), 3) if all_mad_temp_aut_pos else None,
            "mean_fruiting_presence_pct": round(float(np.mean(all_mad_temp_year_pos)) * 100.0, 1) if all_mad_temp_year_pos else None,
            "mean_fruiting_year_ctrl_pct": round(float(np.mean(all_mad_temp_year_bg)) * 100.0, 1) if all_mad_temp_year_bg else None,
            "mean_fruiting_autumn_presence_pct": round(float(np.mean(all_mad_temp_aut_pos)) * 100.0, 1) if all_mad_temp_aut_pos else None,
            "mean_fruiting_autumn_ctrl_pct": round(float(np.mean(all_mad_temp_aut_bg)) * 100.0, 1) if all_mad_temp_aut_bg else None,
        },
        "per_species": per_sp_summary,
        "false_negative_limiting_factors": dict(fn_factors.most_common(8)),
    }
    out_file = DATA_DIR / "validation" / "experimental_metrics_report.json"
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild zones with real IGN/MFE25 and run GBIF+ERA5 validation.")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild zones from real downloaded IGN MDT & MFE25.")
    parser.add_argument("--fetch-era5", action="store_true", help="Download required yearly ERA5-Land archives.")
    parser.add_argument("--validate", action="store_true", help="Run experimental GBIF + ERA5 validation benchmark.")
    args = parser.parse_args()

    if args.rebuild:
        rebuild_zones_with_real_layers()
    if args.fetch_era5:
        fetch_required_era5_for_gbif()
    if args.validate:
        run_experimental_benchmark()


if __name__ == "__main__":
    main()

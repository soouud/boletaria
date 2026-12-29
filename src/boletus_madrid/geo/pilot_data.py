"""Pilot static layer generator & real-data GeoTIFF/MFE25 ingestion helpers.

Generates a geophysically faithful static layer stack for the Sierra de Guadarrama pilot zone
(Valle del Lozoya - Puerto de la Morcuera - Puerto de Canencia) anchored to real coordinates,
and provides hooks to ingest official IGN MDT02 / MFE25 / SoilGrids rasters when downloaded.
"""

from pathlib import Path
from typing import Dict, Optional, Tuple
import numpy as np
from scipy.ndimage import gaussian_filter
import tifffile

from ..config import PilotConfig
from .crs import wgs84_to_utm30n, utm30n_to_wgs84
from .io import GridSpec
from .terrain import compute_all_terrain
from .solar import compute_daily_solar_radiation

HOST_CODES = {
    0: "pasture_bare",
    1: "pinus_sylvestris",
    2: "quercus_pyrenaica",
    3: "castanea_sativa",
    4: "fagus_sylvatica",
    5: "quercus_ilex",
    6: "cistus_ladanifer",
}

HOST_LABELS_ES = {
    0: "Pastizal / Roquedo / Urbano",
    1: "Pinar de pino silvestre (Pinus sylvestris)",
    2: "Rebollar / Melojar (Quercus pyrenaica)",
    3: "Castañar / Frondosas mixtas (Castanea sativa)",
    4: "Hayedo / Bosque umbrío (Fagus sylvatica)",
    5: "Encinar serrano (Quercus ilex)",
    6: "Jaral silíceo (Cistus ladanifer)",
}

OPEN_HABITAT_CODES = {
    0: "no_apto",
    1: "pastizal_seco",
    2: "pastizal_matorral_erial",
    3: "dehesa_abierta",
    4: "prado_fresco",
}

OPEN_HABITAT_LABELS_ES = {
    0: "No apto (urbano, agua, roquedo, regadío o bosque cerrado)",
    1: "Pastizal seco / herbazal (hábitat óptimo de Eryngium campestre)",
    2: "Pastizal-matorral / erial / barbecho abierto",
    3: "Dehesa o arbolado claro (FCC < 35 %)",
    4: "Prado fresco / pastizal subalpino",
}

LEGAL_LABELS_ES = {
    0: "Prohibido — Parque Nacional Sierra de Guadarrama (Reserva / Uso Restringido)",
    1: "Regulado — Coto Micológico Municipal (Permiso requerido, cupo 5–10 kg/día)",
    2: "General — Monte sin coto específico (Normativa autonómica, máx. cesta y navaja)",
}


def build_pilot_grid(cfg: PilotConfig) -> GridSpec:
    """Create master EPSG:25830 GridSpec covering the pilot bounding box."""
    min_x, min_y = wgs84_to_utm30n(cfg.bbox_wgs84.min_lon, cfg.bbox_wgs84.min_lat)
    max_x, max_y = wgs84_to_utm30n(cfg.bbox_wgs84.max_lon, cfg.bbox_wgs84.max_lat)

    res = cfg.resolution_m
    min_x_snap = float(np.floor(min_x / res) * res)
    max_y_snap = float(np.ceil(max_y / res) * res)
    width = int(np.ceil((max_x - min_x_snap) / res))
    height = int(np.ceil((max_y_snap - min_y) / res))

    return GridSpec(
        crs=cfg.crs,
        min_x=min_x_snap,
        max_y=max_y_snap,
        resolution_m=res,
        width=width,
        height=height,
    )


def _fbm_noise(shape: Tuple[int, int], seed: int = 42) -> np.ndarray:
    """Multi-octave smooth fractional Brownian noise for realistic micro-relief & canopy texture."""
    rng = np.random.default_rng(seed)
    acc = np.zeros(shape, dtype=np.float64)
    for sigma, weight in ((24.0, 0.55), (10.0, 0.30), (3.5, 0.15)):
        layer = gaussian_filter(rng.standard_normal(shape), sigma=sigma, mode="reflect")
        layer = (layer - layer.mean()) / (layer.std() + 1e-8)
        acc += weight * layer
    return acc


def synthesize_guadarrama_dem(grid: GridSpec) -> np.ndarray:
    """Construct a realistic DEM for Valle del Lozoya - Morcuera - Canencia (meters).

    Anchored to real WGS84 coordinates of:
    - Río Lozoya valley axis (Rascafría ~40.904N,-3.881E to Lozoya ~40.950N,-3.790E)
    - Cuerda Larga / Cabezas de Hierro ridge along south-west (40.805N)
    - Puerto de la Morcuera (40.829N, -3.831E, ~1796 m)
    - Puerto de Canencia (40.869N, -3.767E, ~1524 m)
    - Peñalara massif eastern slopes (west edge ~40.85N, -3.94E, ~2300 m)
    """
    x_grid, y_grid = grid.meshgrid_xy()
    lon, lat = utm30n_to_wgs84(x_grid, y_grid)

    # Valley axis line from Rascafría (40.903, -3.882) to Lozoya reservoir (40.946, -3.770)
    # Parameterize valley center latitude as function of longitude
    valley_lat = 40.902 + 0.38 * (lon - (-3.885))
    dist_valley_deg = np.abs(lat - valley_lat)

    # Valley floor drops gently eastward from 1175 m (Rascafría) to 1075 m (Pinilla)
    valley_floor = 1165.0 - 520.0 * np.clip(lon - (-3.885), -0.05, 0.16)

    # South flank climbs sharply toward Cuerda Larga / Morcuera (~1950-2260 m)
    south_mask = lat < valley_lat
    south_climb = np.where(
        south_mask,
        1250.0 * (1.0 - np.exp(-((dist_valley_deg / 0.052) ** 1.45))),
        0.0,
    )
    # Morcuera pass saddle depression around (-3.831, 40.829)
    d_morcuera = np.hypot((lon - (-3.831)) * 0.76, lat - 40.829)
    morcuera_saddle = -360.0 * np.exp(-((d_morcuera / 0.022) ** 2))

    # Canencia pass saddle & eastern ridge around (-3.767, 40.869)
    d_canencia = np.hypot((lon - (-3.767)) * 0.76, lat - 40.869)
    canencia_saddle = -180.0 * np.exp(-((d_canencia / 0.024) ** 2))

    # North flank climbs toward Montes Carpetanos / Reajo Alto (~1850-2050 m)
    north_climb = np.where(
        ~south_mask,
        920.0 * (1.0 - np.exp(-((dist_valley_deg / 0.055) ** 1.35))),
        0.0,
    )

    # Western Peñalara / Dos Hermanas massif rise
    west_rise = 980.0 * np.exp(-(((lon - (-3.955)) / 0.048) ** 2)) * np.exp(
        -(((lat - 40.855) / 0.055) ** 2)
    )

    # Dendritic tributary ravines perpendicular to the valley (Arroyo Angostura, Canencia, Artiñuelo)
    ravine_wave = np.sin(lon * 195.0 + 0.6 * np.sin(lat * 110.0))
    ravines = -75.0 * np.maximum(ravine_wave, 0.0) * np.clip(dist_valley_deg / 0.025, 0.0, 1.0)

    micro_relief = 42.0 * _fbm_noise((grid.height, grid.width), seed=101)

    dem = valley_floor + south_climb + north_climb + west_rise + morcuera_saddle + canencia_saddle + ravines + micro_relief
    dem = np.maximum(dem, 1040.0)
    return gaussian_filter(dem, sigma=0.7, mode="nearest").astype(np.float32)


def synthesize_ecological_and_legal_layers(
    grid: GridSpec,
    dem: np.ndarray,
    terrain: Dict[str, np.ndarray],
) -> Dict[str, np.ndarray]:
    """Generate host vegetation (MFE25-style), FCC (LiDAR-style), soil pH/texture, and legal zones."""
    x_grid, y_grid = grid.meshgrid_xy()
    lon, lat = utm30n_to_wgs84(x_grid, y_grid)
    shape = dem.shape

    patch_noise = _fbm_noise(shape, seed=202)
    canopy_noise = _fbm_noise(shape, seed=303)
    soil_noise = _fbm_noise(shape, seed=404)

    northness = terrain["northness"]
    twi = terrain["twi"]
    slope = terrain["slope_deg"]

    # Host tree belts matching Guadarrama ecology:
    # 0=pasture/alpine, 1=Pinus sylvestris, 2=Quercus pyrenaica, 3=Castanea, 4=Fagus, 5=Quercus ilex, 6=Cistus
    host = np.zeros(shape, dtype=np.int16)

    # Lower belt (< 1280 m): Quercus pyrenaica melojares & valley pastures, some Q. ilex/Cistus on warm south slopes
    melojar_mask = (dem >= 1060) & (dem <= 1480) & (slope < 32)
    host[melojar_mask] = 2

    warm_low = (dem < 1230) & (northness < -0.25) & (patch_noise > 0.25)
    host[warm_low] = 5  # Q. ilex
    jaral = (dem < 1260) & (northness < -0.35) & (patch_noise > 0.85)
    host[jaral] = 6  # Cistus ladanifer

    # Montane pine belt (1320 - 1960 m): Pinus sylvestris (Rascafría / Morcuera / Canencia)
    pine_mask = (dem >= 1320) & (dem <= 1980) & (slope < 34)
    # Ecotone mixing between 1320 and 1480 m
    ecotone = (dem >= 1320) & (dem < 1480) & (patch_noise < -0.1)
    host[pine_mask & ~ecotone] = 1

    # Humid pockets in Canencia / shaded ravines: Fagus / Castanea micro-habitats
    humid_pocket = (twi > 8.2) & (northness > 0.25) & (dem >= 1150) & (dem <= 1550) & (patch_noise > 0.4)
    host[humid_pocket] = 4  # Fagus sylvatica / humid birch-beech pockets
    castanea_pocket = (twi > 7.6) & (dem >= 1080) & (dem <= 1340) & (lon > -3.82) & (patch_noise > 0.55)
    host[castanea_pocket] = 3  # Castanea sativa

    # Valley floor meadows / urban Rascafría & Lozoya reservoir clearings
    reservoir_or_meadow = (dem < 1110) & (twi > 9.0)
    host[reservoir_or_meadow] = 0
    # High alpine summits (> 1980 m) or very steep scree (> 34 deg): treeless
    host[(dem > 1980) | (slope > 34)] = 0

    # Canopy cover (FCC %): highest in pine/melojar/fagus, lower in jaral & clearings
    base_fcc = np.zeros(shape, dtype=np.float32)
    base_fcc[host == 1] = 72.0
    base_fcc[host == 2] = 66.0
    base_fcc[host == 3] = 75.0
    base_fcc[host == 4] = 84.0
    base_fcc[host == 5] = 48.0
    base_fcc[host == 6] = 28.0
    base_fcc[host == 0] = 6.0

    fcc_pct = np.clip(base_fcc + 14.0 * canopy_noise - 0.35 * np.maximum(slope - 15.0, 0.0), 0.0, 98.0)

    # Soil pH (acidic granite & gneiss of Guadarrama: 4.5 - 5.9)
    # Slightly more acidic under conifers and higher altitude
    soil_ph = 5.35 - 0.25 * (host == 1) - 0.15 * ((dem - 1200.0) / 800.0) + 0.22 * soil_noise
    soil_ph = np.clip(soil_ph, 4.3, 6.5).astype(np.float32)

    # Sandy-loam granite weathering texture (% sand: 55-76%)
    soil_sand_pct = np.clip(64.0 + 5.0 * soil_noise - 1.5 * np.clip(twi - 7.0, 0.0, 4.0), 45.0, 82.0).astype(np.float32)

    # Legal zones in Guadarrama:
    # 0 = Parque Nacional (west/Peñalara + upper Cuerda Larga high belt > 1820m & west of -3.88)
    # 1 = Coto Micológico Regulado (Rascafría, Lozoya, Canencia, Miraflores MUPs)
    # 2 = Zona sin coto específico / perímetro exterior
    legal_zone = np.full(shape, 2, dtype=np.int16)
    coto_mask = (host != 0) & (dem >= 1090) & (lat <= 40.945)
    legal_zone[coto_mask] = 1

    # Parque Nacional Sierra de Guadarrama approximate boundary on western & Cuerda Larga massif
    pn_west = (lon < -3.895) & (lat < 40.905)
    pn_cuerda = (lat < 40.828) & (dem > 1750)
    legal_zone[pn_west | pn_cuerda] = 0

    return {
        "host_id": host.astype(np.float32),
        "fcc_pct": fcc_pct.astype(np.float32),
        "soil_ph": soil_ph,
        "soil_sand_pct": soil_sand_pct,
        "legal_zone": legal_zone.astype(np.float32),
    }


def synthesize_zone_dem(zone_id: str, grid: GridSpec) -> np.ndarray:
    """Synthesize geophysically faithful DEM for any of the 4 Madrid study zones."""
    if zone_id == "guadarrama_lozoya":
        return synthesize_guadarrama_dem(grid)

    x_grid, y_grid = grid.meshgrid_xy()
    lon, lat = utm30n_to_wgs84(x_grid, y_grid)
    shape = (grid.height, grid.width)

    if zone_id == "alto_guadarrama":
        # Siete Picos / Bola del Mundo ridge along north (40.80N) dropping south to Cercedilla (1150m)
        ridge_lat = 40.798 + 0.12 * (lon - (-4.03))
        dist_ridge = np.abs(lat - ridge_lat)
        base = 2160.0 - 980.0 * (1.0 - np.exp(-((dist_ridge / 0.042) ** 1.35)))
        # Fuenfría pass valley running N-S around lon -4.055
        fuenfria = -260.0 * np.exp(-(((lon - (-4.055)) / 0.018) ** 2))
        navacerrada = -210.0 * np.exp(-(((lon - (-4.003)) / 0.016) ** 2)) * np.exp(-(((lat - 40.789) / 0.018) ** 2))
        ravines = -55.0 * np.maximum(np.sin(lon * 210.0 + 0.5 * np.sin(lat * 130.0)), 0.0)
        dem = np.maximum(base + fuenfria + navacerrada + ravines + 38.0 * _fbm_noise(shape, seed=501), 1120.0)
    elif zone_id == "sierra_rincon":
        # Steep slate/gneiss valleys of Río Jarama (Montejo) & Puebla de la Sierra (1050 - 1920 m)
        jarama_lon = -3.49 + 0.18 * (lat - 41.06)
        dist_valley = np.abs(lon - jarama_lon)
        base = 1120.0 + 760.0 * (1.0 - np.exp(-((dist_valley / 0.045) ** 1.3)))
        north_crest = 320.0 * np.clip((lat - 41.07) / 0.06, 0.0, 1.0)
        ravines = -65.0 * np.maximum(np.sin(lat * 185.0 + 0.7 * np.sin(lon * 120.0)), 0.0)
        dem = np.maximum(base + north_crest + ravines + 45.0 * _fbm_noise(shape, seed=601), 1020.0)
    elif zone_id == "sierra_oeste":
        # Granitic foothills: Peña de Cenicientos (1252 m), Rozas de Puerto Real (900 m), Cadalso (800 m)
        d_pena = np.hypot((lon - (-4.445)) * 0.76, lat - 40.285)
        d_rozas = np.hypot((lon - (-4.485)) * 0.76, lat - 40.315)
        base = 630.0 + 280.0 * np.clip((lat - 40.23) / 0.14, 0.0, 1.0)
        pena = 490.0 * np.exp(-((d_pena / 0.032) ** 2))
        rozas_high = 260.0 * np.exp(-((d_rozas / 0.040) ** 2))
        valleys = -45.0 * np.maximum(np.sin(lon * 150.0 + lat * 90.0), 0.0)
        dem = np.maximum(base + pena + rozas_high + valleys + 32.0 * _fbm_noise(shape, seed=701), 540.0)
    elif zone_id == "soria_pinar_grande":
        # Undulating pine plateau: Pinar Grande / El Amogable, Navaleno, San Leonardo, Cabrejas (1040-1520 m)
        base = 1070.0 + 210.0 * np.clip((lat - 41.74) / 0.17, 0.0, 1.0)
        cabrejas = 210.0 * np.exp(-(((lon - (-2.845)) / 0.068) ** 2 + ((lat - 41.845) / 0.045) ** 2))
        navaleno = 155.0 * np.exp(-(((lon - (-2.975)) / 0.055) ** 2 + ((lat - 41.865) / 0.042) ** 2))
        streams = -48.0 * np.maximum(np.sin(lon * 125.0 + 0.45 * np.sin(lat * 110.0)), 0.0)
        dem = np.maximum(base + cabrejas + navaleno + streams + 34.0 * _fbm_noise(shape, seed=801), 1030.0)
    elif zone_id == "soria_urbion":
        # Sierra de Urbión ridge on north (~2180 m, Laguna Negra cirque) dropping to Duero valley (Vinuesa/Covaleda ~1120 m)
        north_ridge = np.clip((lat - 41.90) / 0.16, 0.0, 1.0)
        base = 1130.0 + 780.0 * (north_ridge ** 1.35)
        d_urbion = np.hypot((lon - (-2.875)) * 0.74, lat - 42.012)
        urbion_peak = 340.0 * np.exp(-((d_urbion / 0.042) ** 2))
        d_laguna = np.hypot((lon - (-2.848)) * 0.74, lat - 42.002)
        cirque = -135.0 * np.exp(-((d_laguna / 0.014) ** 2))
        ravines = -62.0 * np.maximum(np.sin(lon * 145.0 + 0.6 * np.sin(lat * 130.0)), 0.0)
        dem = np.maximum(base + urbion_peak + cirque + ravines + 40.0 * _fbm_noise(shape, seed=901), 1110.0)
    elif zone_id == "segovia_montes":
        # North-facing slope of Sierra de Guadarrama: high crest on south (~2150 m) dropping north to Valsaín/La Granja (~1120 m)
        south_crest = np.clip((40.96 - lat) / 0.15, 0.0, 1.0)
        base = 1125.0 + 910.0 * (south_crest ** 1.25)
        d_navafria = np.hypot((lon - (-3.855)) * 0.76, lat - 40.855)
        navafria_bump = 165.0 * np.exp(-((d_navafria / 0.045) ** 2))
        eresma_valley = -120.0 * np.exp(-(((lon - (-4.015)) / 0.028) ** 2))
        ravines = -52.0 * np.maximum(np.sin(lon * 165.0 + 0.55 * np.sin(lat * 125.0)), 0.0)
        dem = np.maximum(base + navafria_bump + eresma_valley + ravines + 38.0 * _fbm_noise(shape, seed=1001), 1090.0)
    else:
        return synthesize_guadarrama_dem(grid)

    return gaussian_filter(dem, sigma=0.7, mode="nearest").astype(np.float32)


def synthesize_zone_eco_legal(
    zone_id: str,
    grid: GridSpec,
    dem: np.ndarray,
    terrain: Dict[str, np.ndarray],
) -> Dict[str, np.ndarray]:
    """Synthesize zone-specific host vegetation, canopy cover, soil pH/sand, and legal zones."""
    if zone_id == "guadarrama_lozoya":
        return synthesize_ecological_and_legal_layers(grid, dem, terrain)

    x_grid, y_grid = grid.meshgrid_xy()
    lon, lat = utm30n_to_wgs84(x_grid, y_grid)
    shape = dem.shape

    patch_noise = _fbm_noise(shape, seed=210 + len(zone_id))
    canopy_noise = _fbm_noise(shape, seed=310 + len(zone_id))
    soil_noise = _fbm_noise(shape, seed=410 + len(zone_id))
    northness = terrain["northness"]
    twi = terrain["twi"]
    slope = terrain["slope_deg"]

    host = np.zeros(shape, dtype=np.int16)
    legal_zone = np.full(shape, 2, dtype=np.int16)

    if zone_id == "alto_guadarrama":
        host[(dem >= 1150) & (dem < 1380) & (slope < 32)] = 2  # Q. pyrenaica
        host[(dem >= 1340) & (dem <= 1980) & (slope < 34)] = 1  # Pinus sylvestris (Fuenfría/Navacerrada)
        host[(dem > 1980) | (slope > 34)] = 0
        legal_zone[(host != 0) & (dem >= 1200)] = 1
        # Parque Nacional Sierra de Guadarrama on high Siete Picos / Bola del Mundo north belt
        legal_zone[(lat > 40.785) & (dem > 1720)] = 0
        soil_ph = np.clip(5.25 - 0.25 * (host == 1) + 0.20 * soil_noise, 4.3, 6.3)
    elif zone_id == "sierra_rincon":
        # Rich deciduous mosaic: Q. pyrenaica, Castanea, Pinus sylvestris, and Hayedo de Montejo (Fagus)
        host[(dem >= 1050) & (dem <= 1560) & (slope < 33)] = 2
        host[(dem >= 1480) & (dem <= 1850) & (patch_noise < 0.25)] = 1
        host[(twi > 7.4) & (dem >= 1060) & (dem <= 1420) & (patch_noise > 0.35)] = 3  # Castanea
        # Hayedo de Montejo core (strictly prohibited reserve around 41.112N, -3.495E)
        d_montejo = np.hypot((lon - (-3.495)) * 0.76, lat - 41.112)
        hayedo = (d_montejo < 0.022) | ((twi > 7.9) & (northness > 0.2) & (dem >= 1200) & (dem <= 1600) & (patch_noise > 0.2))
        host[hayedo] = 4  # Fagus sylvatica
        host[(dem > 1880) | (slope > 35)] = 0
        legal_zone[host != 0] = 1
        legal_zone[d_montejo < 0.024] = 0  # Hayedo de Montejo: recolección prohibida
        soil_ph = np.clip(5.30 - 0.15 * (host == 4) + 0.22 * soil_noise, 4.4, 6.4)
    elif zone_id == "sierra_oeste":
        # Mediterranean siliceous mosaic: Q. ilex, Q. pyrenaica, Castanea (Rozas), Cistus ladanifer
        host[(dem >= 560) & (dem <= 920) & (slope < 30)] = 5  # Quercus ilex
        host[(dem >= 780) & (dem <= 1180) & (slope < 31)] = 2  # Quercus pyrenaica
        # Castañar de Rozas de Puerto Real (NW corner around -4.48, 40.315)
        d_rozas = np.hypot((lon - (-4.480)) * 0.76, lat - 40.315)
        host[(d_rozas < 0.030) | ((twi > 7.5) & (dem >= 820) & (dem <= 1150) & (patch_noise > 0.3))] = 3
        # Jarales silíceos (Cistus ladanifer) on warm sunny granite slopes
        jaral = (northness < -0.15) & (dem >= 620) & (dem <= 1050) & (patch_noise > 0.35)
        host[jaral] = 6
        host[slope > 32] = 0
        legal_zone[host != 0] = 2  # General regional rules; local MUPs regulated near Rozas
        legal_zone[d_rozas < 0.028] = 1
        soil_ph = np.clip(5.60 - 0.20 * (host == 3) + 0.25 * soil_noise, 4.6, 6.7)
    elif zone_id == "soria_pinar_grande":
        # Classic Pinar Grande / Montes de Soria: dominant Pinus sylvestris with Q. pyrenaica pockets
        host[(dem >= 1040) & (dem <= 1560) & (slope < 32)] = 1  # Pinus sylvestris
        rebollo = (dem >= 1030) & (dem <= 1220) & (twi > 7.6) & (patch_noise > 0.18)
        host[rebollo] = 2  # Quercus pyrenaica
        host[slope > 33] = 0
        legal_zone[host != 0] = 1  # Parque Micológico Montes de Soria (PMSO-50.001)
        soil_ph = np.clip(5.10 - 0.18 * (host == 1) + 0.22 * soil_noise, 4.3, 6.1)
    elif zone_id == "soria_urbion":
        # Sierra de Urbión: montane Pinus sylvestris, beech/oak ravines, Laguna Negra reserve
        host[(dem >= 1120) & (dem <= 1360) & (twi > 7.4) & (patch_noise > 0.15)] = 2  # Q. pyrenaica
        host[(dem >= 1140) & (dem <= 1900) & (slope < 34)] = 1  # Pinus sylvestris
        hayedo_vaguada = (northness > 0.22) & (twi > 7.9) & (dem >= 1250) & (dem <= 1650) & (patch_noise > 0.28)
        host[hayedo_vaguada] = 4  # Fagus sylvatica
        host[(dem > 1920) | (slope > 35)] = 0
        legal_zone[host != 0] = 1  # Coto Micológico Pinares de Urbión
        d_laguna = np.hypot((lon - (-2.848)) * 0.74, lat - 42.002)
        legal_zone[(dem > 1920) | (d_laguna < 0.022)] = 0  # Laguna Negra cirque / high peaks
        soil_ph = np.clip(5.05 - 0.20 * (host == 1) + 0.20 * soil_noise, 4.2, 6.0)
    elif zone_id == "segovia_montes":
        # North-facing Guadarrama (Valsaín & Navafría): Q. pyrenaica foothills, extensive Pinus sylvestris
        host[(dem >= 1090) & (dem < 1340) & (slope < 32)] = 2  # Q. pyrenaica
        host[(dem >= 1280) & (dem <= 1920) & (slope < 34)] = 1  # Pinus sylvestris
        host[(dem > 1940) | (slope > 35)] = 0
        legal_zone[host != 0] = 1  # Montes de Segovia (Micocyl) / Valsaín (OAPN)
        legal_zone[(lat < 40.845) & (dem > 1760)] = 0  # High PNSG reserve belt
        soil_ph = np.clip(5.20 - 0.22 * (host == 1) + 0.22 * soil_noise, 4.3, 6.2)
    elif zone_id == "avila_gredos":
        # Sierra de Gredos / Valle del Alberche & El Tiemblo: Castanea, Q. pyrenaica, P. sylvestris & Q. ilex
        host[(dem >= 650) & (dem < 950) & (slope < 31)] = 5  # Quercus ilex
        host[(dem >= 900) & (dem <= 1380) & (slope < 32)] = 2  # Quercus pyrenaica
        d_tiemblo = np.hypot((lon - (-4.535)) * 0.76, lat - 40.375)
        host[(d_tiemblo < 0.045) | ((twi > 7.5) & (dem >= 850) & (dem <= 1250) & (patch_noise > 0.25))] = 3  # Castanea
        host[(dem >= 1250) & (dem <= 1860) & (slope < 34)] = 1  # Pinus sylvestris / P. pinaster
        host[(dem > 1920) | (slope > 35)] = 0
        legal_zone[host != 0] = 1  # Acotado Micocyl Ávila (AV-50003 / AV-50006)
        legal_zone[dem > 1920] = 0  # Cumbres / alta montaña protegida
        soil_ph = np.clip(5.35 - 0.18 * (host == 1) + 0.24 * soil_noise, 4.4, 6.4)
    else:
        return synthesize_ecological_and_legal_layers(grid, dem, terrain)

    base_fcc = np.zeros(shape, dtype=np.float32)
    base_fcc[host == 1] = 72.0
    base_fcc[host == 2] = 66.0
    base_fcc[host == 3] = 76.0
    base_fcc[host == 4] = 85.0
    base_fcc[host == 5] = 54.0
    base_fcc[host == 6] = 34.0
    base_fcc[host == 0] = 6.0

    fcc_pct = np.clip(base_fcc + 13.0 * canopy_noise - 0.30 * np.maximum(slope - 15.0, 0.0), 0.0, 98.0)
    soil_sand_pct = np.clip(62.0 + 6.0 * soil_noise - 1.5 * np.clip(twi - 7.0, 0.0, 4.0), 45.0, 82.0)

    return {
        "host_id": host.astype(np.float32),
        "fcc_pct": fcc_pct.astype(np.float32),
        "soil_ph": soil_ph.astype(np.float32),
        "soil_sand_pct": soil_sand_pct.astype(np.float32),
        "legal_zone": legal_zone.astype(np.float32),
    }


def build_zone_static_layers(
    zone_cfg,
    dem_override_path: Optional[Path] = None,
) -> Tuple[GridSpec, Dict[str, np.ndarray]]:
    """Build complete static raster stack for a named ZoneConfig."""
    grid = build_pilot_grid(zone_cfg)
    if dem_override_path is not None and dem_override_path.exists():
        dem = load_geotiff_dem(dem_override_path)
    else:
        dem = synthesize_zone_dem(zone_cfg.zone_id, grid)

    terrain = compute_all_terrain(dem, grid.resolution_m)
    eco_legal = synthesize_zone_eco_legal(zone_cfg.zone_id, grid, dem, terrain)

    lat_center = 0.5 * (zone_cfg.bbox_wgs84.min_lat + zone_cfg.bbox_wgs84.max_lat)
    solar_layers = {}
    for key, doy in zone_cfg.solar_reference_days.items():
        solar_layers[f"solar_{key}"] = compute_daily_solar_radiation(
            dem,
            terrain["slope_rad"],
            terrain["aspect_rad"],
            grid.resolution_m,
            doy=doy,
            lat_deg=lat_center,
            step_hours=1.5,
        )

    layers: Dict[str, np.ndarray] = {"dem": dem}
    layers.update({k: v.astype(np.float32) for k, v in terrain.items()})
    layers.update(eco_legal)
    layers.update(solar_layers)
    return grid, layers


def load_geotiff_dem(path: Path) -> np.ndarray:
    """Load an external GeoTIFF DEM (e.g., downloaded from CNIG MDT02) as float32 array."""
    arr = tifffile.imread(str(path)).astype(np.float32)
    return arr


def build_pilot_static_layers(
    cfg: PilotConfig,
    dem_override_path: Optional[Path] = None,
) -> Tuple[GridSpec, Dict[str, np.ndarray]]:
    """Build complete static raster stack (terrain, TWI, 3D solar radiation, hosts, soil, legal)."""
    grid = build_pilot_grid(cfg)
    if dem_override_path is not None and dem_override_path.exists():
        dem = load_geotiff_dem(dem_override_path)
    else:
        dem = synthesize_guadarrama_dem(grid)

    terrain = compute_all_terrain(dem, grid.resolution_m)
    eco_legal = synthesize_ecological_and_legal_layers(grid, dem, terrain)

    # Precompute 3D daily topographic solar radiation (kWh/m^2/day) for key seasonal dates
    lat_center = 0.5 * (cfg.bbox_wgs84.min_lat + cfg.bbox_wgs84.max_lat)
    solar_layers = {}
    for key, doy in cfg.solar_reference_days.items():
        solar_layers[f"solar_{key}"] = compute_daily_solar_radiation(
            dem,
            terrain["slope_rad"],
            terrain["aspect_rad"],
            grid.resolution_m,
            doy=doy,
            lat_deg=lat_center,
            step_hours=1.5,
        )

    layers: Dict[str, np.ndarray] = {"dem": dem}
    layers.update({k: v.astype(np.float32) for k, v in terrain.items()})
    layers.update(eco_legal)
    layers.update(solar_layers)
    return grid, layers

"""3D solar geometry, orographic cast-shadow ray-marching, and daily topographic radiation."""

from typing import Tuple
import numpy as np


def solar_position(doy: int, hour_solar: float, lat_deg: float = 40.88) -> Tuple[float, float]:
    """Return (solar_elevation_deg, solar_azimuth_deg_clockwise_from_north) for given DOY & solar hour."""
    lat_rad = np.deg2rad(lat_deg)
    # Cooper's declination equation
    decl_rad = np.deg2rad(23.45 * np.sin(np.deg2rad(360.0 * (284.0 + doy) / 365.0)))
    # Hour angle: 15 deg per hour from solar noon (negative morning, positive afternoon)
    hour_angle_rad = np.deg2rad(15.0 * (hour_solar - 12.0))

    sin_elev = (
        np.sin(lat_rad) * np.sin(decl_rad)
        + np.cos(lat_rad) * np.cos(decl_rad) * np.cos(hour_angle_rad)
    )
    sin_elev = float(np.clip(sin_elev, -1.0, 1.0))
    elev_rad = np.arcsin(sin_elev)

    cos_elev = max(np.cos(elev_rad), 1e-6)
    cos_az = (np.sin(decl_rad) - np.sin(lat_rad) * sin_elev) / (np.cos(lat_rad) * cos_elev)
    cos_az = float(np.clip(cos_az, -1.0, 1.0))
    az_rad = np.arccos(cos_az)
    if hour_angle_rad > 0.0:
        az_rad = 2.0 * np.pi - az_rad

    return float(np.rad2deg(elev_rad)), float(np.rad2deg(az_rad))


def compute_cast_shadows(
    dem: np.ndarray,
    res_m: float,
    sun_elev_deg: float,
    sun_az_deg: float,
    max_distance_m: float = 4500.0,
) -> np.ndarray:
    """Compute boolean sunlit mask (1.0 = sunlit, 0.0 = in cast shadow of neighbor peaks).

    Uses vectorized ray-marching along the sun direction vector.
    """
    h, w = dem.shape
    if sun_elev_deg <= 0.5:
        return np.zeros((h, w), dtype=np.float32)

    az_rad = np.deg2rad(sun_az_deg)
    tan_elev = np.tan(np.deg2rad(sun_elev_deg))

    # Sun direction in raster coordinates:
    # Azimuth 0=N (-row), 90=E (+col), 180=S (+row), 270=W (-col)
    dcol_per_m = np.sin(az_rad) / res_m
    drow_per_m = -np.cos(az_rad) / res_m

    rows, cols = np.mgrid[0:h, 0:w].astype(np.float64)
    sunlit = np.ones((h, w), dtype=bool)

    # Geometric step spacing: finer near the cell, coarser far away
    distances = np.concatenate([
        np.arange(res_m, min(600.0, max_distance_m), res_m),
        np.arange(600.0, max_distance_m + 1.0, max(res_m * 2.5, 125.0)),
    ])

    for dist in distances:
        sr = np.rint(rows + drow_per_m * dist).astype(np.int64)
        sc = np.rint(cols + dcol_per_m * dist).astype(np.int64)
        inside = (sr >= 0) & (sr < h) & (sc >= 0) & (sc < w)
        if not np.any(inside):
            break

        sr_c = np.clip(sr, 0, h - 1)
        sc_c = np.clip(sc, 0, w - 1)
        blocking_height = dem + dist * tan_elev
        blocked = inside & (dem[sr_c, sc_c] > blocking_height)
        sunlit &= ~blocked

    return sunlit.astype(np.float32)


def compute_instant_illumination(
    dem: np.ndarray,
    slope_rad: np.ndarray,
    aspect_rad: np.ndarray,
    res_m: float,
    doy: int,
    hour_solar: float,
    lat_deg: float = 40.88,
) -> Tuple[np.ndarray, float, float]:
    """Compute instantaneous direct+diffuse relative irradiance [0..1] for 3D sun visualization."""
    elev_deg, az_deg = solar_position(doy, hour_solar, lat_deg)
    if elev_deg <= 0.5:
        return np.zeros_like(dem, dtype=np.float32), elev_deg, az_deg

    elev_rad = np.deg2rad(elev_deg)
    az_rad = np.deg2rad(az_deg)

    cos_inc = (
        np.sin(elev_rad) * np.cos(slope_rad)
        + np.cos(elev_rad) * np.sin(slope_rad) * np.cos(az_rad - aspect_rad)
    )
    cos_inc = np.maximum(cos_inc, 0.0)
    shadow_mask = compute_cast_shadows(dem, res_m, elev_deg, az_deg)

    sky_view = 0.5 * (1.0 + np.cos(slope_rad))
    illum = 0.82 * cos_inc * shadow_mask + 0.18 * sky_view * np.sin(elev_rad)
    return np.clip(illum, 0.0, 1.0).astype(np.float32), elev_deg, az_deg


def compute_daily_solar_radiation(
    dem: np.ndarray,
    slope_rad: np.ndarray,
    aspect_rad: np.ndarray,
    res_m: float,
    doy: int,
    lat_deg: float = 40.88,
    step_hours: float = 1.0,
) -> np.ndarray:
    """Integrate clear-sky daily topographic solar radiation (kWh/m^2/day) with cast shadows."""
    solar_const_kw = 1.361  # kW/m^2
    sky_view = 0.5 * (1.0 + np.cos(slope_rad))
    daily_kwh = np.zeros_like(dem, dtype=np.float64)

    # Altitude boosts atmospheric clarity slightly in Guadarrama (1000-2200m)
    tau_base = np.clip(0.71 + 0.035 * (dem / 1000.0), 0.70, 0.82)

    hours = np.arange(4.5, 20.5, step_hours)
    for hr in hours:
        elev_deg, az_deg = solar_position(doy, float(hr), lat_deg)
        if elev_deg <= 1.0:
            continue

        elev_rad = np.deg2rad(elev_deg)
        az_rad = np.deg2rad(az_deg)
        air_mass = 1.0 / max(np.sin(elev_rad), 0.08)
        direct_beam_kw = solar_const_kw * (tau_base ** air_mass)

        cos_inc = (
            np.sin(elev_rad) * np.cos(slope_rad)
            + np.cos(elev_rad) * np.sin(slope_rad) * np.cos(az_rad - aspect_rad)
        )
        cos_inc = np.maximum(cos_inc, 0.0)
        sunlit = compute_cast_shadows(dem, res_m, elev_deg, az_deg)

        direct_kw = direct_beam_kw * cos_inc * sunlit
        diffuse_kw = 0.16 * solar_const_kw * np.sin(elev_rad) * sky_view
        daily_kwh += (direct_kw + diffuse_kw) * step_hours

    return daily_kwh.astype(np.float32)

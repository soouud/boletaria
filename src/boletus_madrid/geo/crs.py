"""Coordinate reference conversions: WGS84 <-> ETRS89 UTM Zone 30N (EPSG:25830) and WebMercator tiles.

Implemented with high-precision GRS80/WGS84 Transverse Mercator series (vectorized in NumPy)
so the pipeline works without requiring system GDAL/PROJ libraries.
"""

from typing import Tuple, Union
import numpy as np

# GRS80 / WGS84 ellipsoid constants (EPSG:25830 / EPSG:4326)
_A = 6378137.0
_F = 1.0 / 298.257222101
_E2 = 2.0 * _F - _F * _F
_EP2 = _E2 / (1.0 - _E2)

# UTM Zone 30N parameters
_K0 = 0.9996
_LON0_RAD = np.deg2rad(-3.0)
_FE = 500000.0
_FN = 0.0

ArrayLike = Union[float, np.ndarray]


def _meridional_arc(phi: np.ndarray) -> np.ndarray:
    e2 = _E2
    e4 = e2 * e2
    e6 = e4 * e2
    return _A * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * phi
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * np.sin(2.0 * phi)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * np.sin(4.0 * phi)
        - (35.0 * e6 / 3072.0) * np.sin(6.0 * phi)
    )


def wgs84_to_utm30n(lon_deg: ArrayLike, lat_deg: ArrayLike) -> Tuple[np.ndarray, np.ndarray]:
    """Convert WGS84 longitude/latitude (degrees) to ETRS89 UTM Zone 30N (meters)."""
    lon = np.asarray(lon_deg, dtype=np.float64)
    lat = np.asarray(lat_deg, dtype=np.float64)

    phi = np.deg2rad(lat)
    lam = np.deg2rad(lon)

    sin_phi = np.sin(phi)
    cos_phi = np.cos(phi)
    tan_phi = np.tan(phi)

    n = _A / np.sqrt(1.0 - _E2 * sin_phi * sin_phi)
    t = tan_phi * tan_phi
    c = _EP2 * cos_phi * cos_phi
    a_term = cos_phi * (lam - _LON0_RAD)
    m = _meridional_arc(phi)

    a2 = a_term * a_term
    a3 = a2 * a_term
    a4 = a2 * a2
    a5 = a4 * a_term
    a6 = a4 * a2

    easting = _FE + _K0 * n * (
        a_term
        + (1.0 - t + c) * a3 / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * _EP2) * a5 / 120.0
    )

    northing = _FN + _K0 * (
        m
        + n
        * tan_phi
        * (
            a2 / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * a4 / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * _EP2) * a6 / 720.0
        )
    )
    return easting, northing


def utm30n_to_wgs84(easting: ArrayLike, northing: ArrayLike) -> Tuple[np.ndarray, np.ndarray]:
    """Convert ETRS89 UTM Zone 30N (meters) to WGS84 longitude/latitude (degrees)."""
    x = np.asarray(easting, dtype=np.float64) - _FE
    y = np.asarray(northing, dtype=np.float64) - _FN

    e1 = (1.0 - np.sqrt(1.0 - _E2)) / (1.0 + np.sqrt(1.0 - _E2))
    m = y / _K0
    mu = m / (_A * (1.0 - _E2 / 4.0 - 3.0 * _E2 ** 2 / 64.0 - 5.0 * _E2 ** 3 / 256.0))

    phi1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * e1 ** 3 / 32.0) * np.sin(2.0 * mu)
        + (21.0 * e1 ** 2 / 16.0 - 55.0 * e1 ** 4 / 32.0) * np.sin(4.0 * mu)
        + (151.0 * e1 ** 3 / 96.0) * np.sin(6.0 * mu)
        + (1097.0 * e1 ** 4 / 512.0) * np.sin(8.0 * mu)
    )

    sin_phi1 = np.sin(phi1)
    cos_phi1 = np.cos(phi1)
    tan_phi1 = np.tan(phi1)

    c1 = _EP2 * cos_phi1 * cos_phi1
    t1 = tan_phi1 * tan_phi1
    n1 = _A / np.sqrt(1.0 - _E2 * sin_phi1 * sin_phi1)
    r1 = _A * (1.0 - _E2) / ((1.0 - _E2 * sin_phi1 * sin_phi1) ** 1.5)
    d = x / (n1 * _K0)

    d2 = d * d
    d3 = d2 * d
    d4 = d2 * d2
    d5 = d4 * d
    d6 = d4 * d2

    lat = phi1 - (n1 * tan_phi1 / r1) * (
        d2 / 2.0
        - (5.0 + 3.0 * t1 + 10.0 * c1 - 4.0 * c1 * c1 - 9.0 * _EP2) * d4 / 24.0
        + (61.0 + 90.0 * t1 + 298.0 * c1 + 45.0 * t1 * t1 - 252.0 * _EP2 - 3.0 * c1 * c1) * d6 / 720.0
    )

    lon = _LON0_RAD + (
        d
        - (1.0 + 2.0 * t1 + c1) * d3 / 6.0
        + (5.0 - 2.0 * c1 + 28.0 * t1 - 3.0 * c1 * c1 + 8.0 * _EP2 + 24.0 * t1 * t1) * d5 / 120.0
    ) / cos_phi1

    return np.rad2deg(lon), np.rad2deg(lat)


def tile_bounds_wgs84(z: int, x: int, y: int) -> Tuple[float, float, float, float]:
    """Return (min_lon, min_lat, max_lon, max_lat) for a WebMercator slippy tile."""
    n = 2.0 ** z
    min_lon = x / n * 360.0 - 180.0
    max_lon = (x + 1) / n * 360.0 - 180.0
    max_lat = float(np.rad2deg(np.arctan(np.sinh(np.pi * (1.0 - 2.0 * y / n)))))
    min_lat = float(np.rad2deg(np.arctan(np.sinh(np.pi * (1.0 - 2.0 * (y + 1) / n)))))
    return min_lon, min_lat, max_lon, max_lat


def tile_pixel_lonlat(z: int, x: int, y: int, size: int = 256) -> Tuple[np.ndarray, np.ndarray]:
    """Return 2D arrays of (lon, lat) at pixel centers of a WebMercator slippy tile."""
    n = 2.0 ** z
    px = np.arange(size, dtype=np.float64) + 0.5
    py = np.arange(size, dtype=np.float64) + 0.5

    xf = x + px / size
    yf = y + py / size

    lons = xf / n * 360.0 - 180.0
    lats = np.rad2deg(np.arctan(np.sinh(np.pi * (1.0 - 2.0 * yf / n))))
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    return lon_grid, lat_grid

"""Terrain derivatives: slope, aspect, topographic position index (TPI), and MFD TWI."""

import heapq
from typing import Dict, Tuple
import numpy as np
from scipy.interpolate import griddata
from scipy.ndimage import (
    binary_dilation,
    grey_closing,
    grey_opening,
    maximum_filter,
    median_filter,
    minimum_filter,
    uniform_filter,
)

SPIKE_M = 25.0  # a real needle or pit under 25 m wide is not this tall; the noise of the IGN model is, up to 378 m
CLIFF_M = 60.0  # height over the neighbours that only a few real cliffs reach (one cell in three comarcas, none in the rest)


def clean_spikes(fine: np.ndarray, height_m: float = SPIKE_M, cells: int = 5) -> Tuple[np.ndarray, np.ndarray]:
    """Remove needles and pits narrower than `cells` from the 5 m terrain model: (clean model, cells replaced).

    The IGN model keeps returns of the laser that never touched the ground, in lines, as in the south-west of Cantalojas.
    A slope or a ridge wider than that stays as it is.
    """
    dem = fine.astype(np.float32).copy()
    noise = np.zeros(dem.shape, dtype=bool)
    size = (cells, cells)
    for _ in range(8):  # what hides next to a needle shows up once the needle is gone
        found = False
        for tall in (dem - grey_opening(dem, size) > height_m, grey_closing(dem, size) - dem > height_m):
            new = tall & ~noise
            if not new.any():
                continue
            found = True
            noise |= binary_dilation(new)
            rim = binary_dilation(noise, iterations=3) & ~noise
            holes = np.argwhere(noise)
            fill = griddata(np.argwhere(rim), dem[rim], holes, method="linear")
            near = griddata(np.argwhere(rim), dem[rim], holes, method="nearest")  # corners outside the rim
            dem[noise] = np.where(np.isfinite(fill), fill, near)
        if not found:
            break
    return dem, noise


def repair_dem(dem: np.ndarray, fine: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Correct the cells of a coarse model that took their height from a spike: (corrected model, cells replaced).

    `fine` is the 5 m model of the same rectangle. A cell is wrong when it has noise inside and its height does not exist
    in the clean ground of that cell; then its noisy neighbours are also redone. All the other cells keep their value.
    Noise wider than 25 m survives in the clean model, so a new height only counts if it suits the neighbours better.
    """
    k = fine.shape[0] // dem.shape[0]
    if fine.shape != (dem.shape[0] * k, dem.shape[1] * k):
        raise ValueError("El modelo de 5 m no coincide con la malla")
    clean, noise = clean_spikes(fine)
    blocks = (dem.shape[0], k, dem.shape[1], k)
    noisy = noise.reshape(blocks).any(axis=(1, 3))
    mean = clean.reshape(blocks).mean(axis=(1, 3))
    centre = np.s_[k // 2 :: k, k // 2 :: k]
    top, bottom = maximum_filter(clean, k + 1)[centre], minimum_filter(clean, k + 1)[centre]
    wrong = noisy & ((dem > top + 2.0) | (dem < bottom - 2.0))
    wrong |= noisy & (np.abs(dem - mean) > 10.0) & binary_dilation(wrong, np.ones((3, 3), dtype=bool), iterations=2)
    out, done = dem.astype(np.float64), np.zeros(dem.shape, dtype=bool)
    while True:  # among many spikes the median is also wrong, until some of them are gone
        around = median_filter(out, 5)
        better = wrong & ~done & (np.abs(mean - around) < np.abs(out - around))
        if not better.any():
            return out.astype(np.float32), done
        out[better], done = np.rint(mean[better]), done | better


def cliff_cells(dem: np.ndarray, height_m: float = CLIFF_M) -> np.ndarray:
    """Cells much higher or lower than the median of the 5x5 around them: a few real cliffs, or a broken model."""
    d = dem.astype(np.float64)
    return np.abs(d - median_filter(d, 5)) > height_m


def fill_depressions(dem: np.ndarray, epsilon: float = 1e-4) -> np.ndarray:
    """Priority-Flood pit filling so hydrological flow routes smoothly without sink traps."""
    h, w = dem.shape
    filled = dem.astype(np.float64).copy()
    visited = np.zeros((h, w), dtype=bool)
    pq = []

    # Seed boundary pixels
    for r in range(h):
        for c in (0, w - 1):
            if not visited[r, c]:
                visited[r, c] = True
                heapq.heappush(pq, (filled[r, c], r, c))
    for c in range(1, w - 1):
        for r in (0, h - 1):
            if not visited[r, c]:
                visited[r, c] = True
                heapq.heappush(pq, (filled[r, c], r, c))

    neighbors = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    while pq:
        elev, r, c = heapq.heappop(pq)
        for dr, dc in neighbors:
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w and not visited[nr, nc]:
                visited[nr, nc] = True
                if filled[nr, nc] <= elev:
                    filled[nr, nc] = elev + epsilon
                heapq.heappush(pq, (filled[nr, nc], nr, nc))

    return filled


def compute_slope_aspect(dem: np.ndarray, res_m: float) -> Dict[str, np.ndarray]:
    """Compute Horn's 3x3 slope (deg, rad) and aspect (deg clockwise from North)."""
    z = np.pad(dem.astype(np.float64), 1, mode="edge")
    dz_dx = (
        (z[:-2, 2:] + 2.0 * z[1:-1, 2:] + z[2:, 2:])
        - (z[:-2, :-2] + 2.0 * z[1:-1, :-2] + z[2:, :-2])
    ) / (8.0 * res_m)

    # Note: row index increases southward, so North - South gives +dz/dy northward
    dz_dy_north = (
        (z[:-2, :-2] + 2.0 * z[:-2, 1:-1] + z[:-2, 2:])
        - (z[2:, :-2] + 2.0 * z[2:, 1:-1] + z[2:, 2:])
    ) / (8.0 * res_m)

    tan_slope = np.hypot(dz_dx, dz_dy_north)
    slope_rad = np.arctan(tan_slope)
    slope_deg = np.rad2deg(slope_rad)

    # Aspect clockwise from North: direction of steepest descent (-dz/dx, -dz/dy_north)
    aspect_rad = np.arctan2(-dz_dx, -dz_dy_north)
    aspect_deg = np.mod(np.rad2deg(aspect_rad), 360.0)

    return {
        "slope_rad": slope_rad,
        "slope_deg": slope_deg,
        "tan_slope": tan_slope,
        "aspect_rad": aspect_rad,
        "aspect_deg": aspect_deg,
        "northness": np.cos(aspect_rad),
        "eastness": np.sin(aspect_rad),
    }


def compute_tpi(dem: np.ndarray, radius_m: float, res_m: float) -> np.ndarray:
    """Compute Topographic Position Index: positive on ridges, negative in valleys/hollows."""
    win = max(3, int(round(2.0 * radius_m / res_m)) | 1)
    local_mean = uniform_filter(dem.astype(np.float64), size=win, mode="nearest")
    return dem.astype(np.float64) - local_mean


def compute_twi_mfd(dem: np.ndarray, tan_slope: np.ndarray, res_m: float) -> np.ndarray:
    """Compute Topographic Wetness Index using Quinn's (1991) Multiple Flow Direction."""
    filled = fill_depressions(dem)
    h, w = filled.shape
    area = np.ones((h, w), dtype=np.float64) * (res_m * res_m)

    # Topological order: highest elevation to lowest
    order = np.argsort(filled.ravel())[::-1]
    offsets = [
        (-1, 0, res_m, 0.5),
        (1, 0, res_m, 0.5),
        (0, -1, res_m, 0.5),
        (0, 1, res_m, 0.5),
        (-1, -1, res_m * np.sqrt(2.0), 0.354),
        (-1, 1, res_m * np.sqrt(2.0), 0.354),
        (1, -1, res_m * np.sqrt(2.0), 0.354),
        (1, 1, res_m * np.sqrt(2.0), 0.354),
    ]

    flat_elev = filled.ravel()
    for idx in order:
        r = idx // w
        c = idx % w
        z0 = flat_elev[idx]
        a0 = area[r, c]

        weights = []
        targets = []
        w_sum = 0.0
        for dr, dc, dist, contour_fac in offsets:
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                dz = z0 - filled[nr, nc]
                if dz > 0.0:
                    wt = (dz / dist) * (contour_fac * res_m)
                    weights.append(wt)
                    targets.append((nr, nc))
                    w_sum += wt

        if w_sum > 0.0:
            inv_sum = a0 / w_sum
            for (nr, nc), wt in zip(targets, weights):
                area[nr, nc] += wt * inv_sum

    # Specific catchment area a = A / contour_width
    specific_area = area / res_m
    safe_tan = np.maximum(tan_slope, 0.015)
    twi = np.log(specific_area / safe_tan)
    return twi


def compute_all_terrain(dem: np.ndarray, res_m: float) -> Dict[str, np.ndarray]:
    """Compute complete terrain & hydrological feature set from a DEM."""
    sa = compute_slope_aspect(dem, res_m)
    tpi_local = compute_tpi(dem, radius_m=250.0, res_m=res_m)
    tpi_broad = compute_tpi(dem, radius_m=750.0, res_m=res_m)
    twi = compute_twi_mfd(dem, sa["tan_slope"], res_m)

    # Normalized wind exposure index [0..1]: 1 on exposed high ridges, 0 in deep sheltered hollows
    wind_exposure = np.clip(0.5 + tpi_local / 60.0 + 0.25 * (tpi_broad / 150.0), 0.0, 1.0)

    return {
        **sa,
        "tpi_local": tpi_local,
        "tpi_broad": tpi_broad,
        "twi": twi,
        "wind_exposure": wind_exposure,
    }

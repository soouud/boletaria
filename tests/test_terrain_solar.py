import numpy as np
from boletus_madrid.geo.solar import (
    compute_cast_shadows,
    compute_daily_solar_radiation,
    solar_position,
)
from boletus_madrid.geo.terrain import compute_all_terrain


def test_terrain_twi_valley_higher_than_ridge():
    # V-shaped valley sloping southward so central column is wet convergent channel
    rows, cols = 41, 41
    res = 25.0
    yy, xx = np.mgrid[0:rows, 0:cols]
    valley_dist = np.abs(xx - 20.0)
    dem = 1500.0 + 18.0 * valley_dist - 3.0 * yy

    terr = compute_all_terrain(dem, res_m=res)
    twi = terr["twi"]
    # Valley center (col 20, lower row) must have higher TWI than ridge flank (col 2)
    assert twi[35, 20] > twi[10, 2]
    # Wind exposure must be higher on ridge than in valley bottom
    assert terr["wind_exposure"][10, 2] > terr["wind_exposure"][35, 20]


def test_solar_position_and_cast_shadows():
    elev, az = solar_position(doy=288, hour_solar=12.0, lat_deg=40.88)
    assert 35.0 < elev < 45.0
    assert 175.0 < az < 185.0  # Due south at solar noon

    # Steep east-west wall blocking southern sun at low angle
    dem = np.full((30, 30), 1000.0, dtype=np.float32)
    dem[20, :] = 1600.0  # Tall ridge to the south (larger row index)
    sunlit = compute_cast_shadows(dem, res_m=50.0, sun_elev_deg=25.0, sun_az_deg=180.0)
    # Just north of the wall (row 18) must be in shadow (0.0); south of wall (row 25) must be sunlit (1.0)
    assert sunlit[18, 15] == 0.0
    assert sunlit[25, 15] == 1.0


def test_daily_solar_south_slope_exceeds_north_slope():
    yy, xx = np.mgrid[0:30, 0:30]
    res = 50.0
    # South-facing slope vs North-facing slope
    dem_south = 1400.0 - 12.0 * yy
    dem_north = 1400.0 + 12.0 * yy

    ts = compute_all_terrain(dem_south, res)
    tn = compute_all_terrain(dem_north, res)

    rad_s = compute_daily_solar_radiation(dem_south, ts["slope_rad"], ts["aspect_rad"], res, doy=288, step_hours=2.0)
    rad_n = compute_daily_solar_radiation(dem_north, tn["slope_rad"], tn["aspect_rad"], res, doy=288, step_hours=2.0)
    assert np.mean(rad_s[5:-5, 5:-5]) > np.mean(rad_n[5:-5, 5:-5])


def _decode_terrain_rgb(png_bytes: bytes) -> np.ndarray:
    import io
    from PIL import Image

    rgb = np.array(Image.open(io.BytesIO(png_bytes)), dtype=np.float64)
    return -10000.0 + (rgb[:, :, 0] * 65536.0 + rgb[:, :, 1] * 256.0 + rgb[:, :, 2]) * 0.1


def test_multizone_terrain_tiles_continuous_and_unclamped():
    import time
    from boletus_madrid.model.engine import MultiZoneEngine

    eng = MultiZoneEngine()
    # 1) Sierra Oeste low valleys (435-740 m) must NOT be flattened to 740 m
    elev_so = _decode_terrain_rgb(eng.render_terrain_rgb_tile(12, 1998, 1546))
    assert float(elev_so.min()) < 600.0

    # 2) Stitch a 2x2 mosaic across Sierra del Rincón northern edge (zero seam cliffs)
    tiles = {}
    for dy in (0, 1):
        for dx in (0, 1):
            tiles[(dy, dx)] = _decode_terrain_rgb(eng.render_terrain_rgb_tile(12, 2008 + dx, 1533 + dy))
    mosaic = np.block([[tiles[(0, 0)], tiles[(0, 1)]], [tiles[(1, 0)], tiles[(1, 1)]]])
    # Check tile-boundary seam continuity (row 255->256 and col 255->256)
    h_seam = np.abs(mosaic[256, :] - mosaic[255, :]).max()
    v_seam = np.abs(mosaic[:, 256] - mosaic[:, 255]).max()
    assert h_seam < 25.0
    assert v_seam < 25.0

    # 3) LRU cache warm lookup must be nearly instantaneous (< 5 ms)
    t0 = time.perf_counter()
    eng.render_terrain_rgb_tile(12, 2008, 1533)
    assert (time.perf_counter() - t0) * 1000.0 < 5.0

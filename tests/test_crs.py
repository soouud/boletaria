import numpy as np
from boletus_madrid.geo.crs import (
    tile_bounds_wgs84,
    tile_pixel_lonlat,
    utm30n_to_wgs84,
    wgs84_to_utm30n,
)


def test_wgs84_utm30n_roundtrip():
    # Rascafría, Puerto de la Morcuera, Puerto de Canencia
    lons = np.array([-3.8806, -3.8310, -3.7670])
    lats = np.array([40.9039, 40.8290, 40.8690])

    x, y = wgs84_to_utm30n(lons, lats)
    # Approximate UTM 30N coordinates for Sierra de Guadarrama (~425-436 km E, ~4520-4529 km N)
    assert np.all((x > 420000) & (x < 445000))
    assert np.all((y > 4515000) & (y < 4535000))

    lon_rt, lat_rt = utm30n_to_wgs84(x, y)
    assert np.allclose(lon_rt, lons, atol=1e-6)
    assert np.allclose(lat_rt, lats, atol=1e-6)


def test_slippy_tile_bounds_cover_guadarrama():
    # Tile around (-3.82, 40.88) at zoom 11 -> x = 1002, y = 770
    min_lon, min_lat, max_lon, max_lat = tile_bounds_wgs84(11, 1002, 770)
    assert min_lon < max_lon
    assert min_lat < max_lat

    lon_g, lat_g = tile_pixel_lonlat(11, 1002, 770, size=64)
    assert lon_g.shape == (64, 64)
    assert lat_g.shape == (64, 64)
    assert np.all((lon_g >= min_lon) & (lon_g <= max_lon))
    assert np.all((lat_g >= min_lat) & (lat_g <= max_lat))

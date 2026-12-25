"""Known places must have the right legal status: a mistake here can get a user fined."""

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR, load_zones_config
from boletus_madrid.geo.legal_official import is_autumn
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector.context_builder import evaluate_permit_access

AUTUMN, SUMMER = "2026-10-20", "2026-07-20"


@pytest.fixture(scope="module")
def engines():
    return MultiZoneEngine().engines


def _legal(engines, zone, lon, lat, day=AUTUMN):
    return engines[zone].inspect_point(lon, lat, species="edulis", target_date=day, public_api=True)


def _access(legal, permit):
    return evaluate_permit_access(
        legal_info=legal, zone_id="guadarrama_lozoya", zone_name="Valle del Lozoya", target_date_iso=AUTUMN,
        user_permits=[permit])


def test_hayedo_de_montejo_is_prohibited(engines):
    out = _legal(engines, "sierra_rincon", -3.5026, 41.1186)
    assert out["legal"]["harvest_allowed"] is False
    assert "Hayedo de Montejo" in out["legal"]["label"]
    assert "scores" not in out


def test_morcuera_is_a_rascafria_coto(engines):
    legal = _legal(engines, "guadarrama_lozoya", -3.8515, 40.8480)["legal"]
    assert legal["harvest_allowed"] is True
    assert legal["municipality"] == "Rascafría" and "rascafria.org" in legal["permit_url"]


def test_restricted_b_is_autumn_only(engines):
    eng = engines["guadarrama_lozoya"]
    rows, cols = np.nonzero(eng.static["legal_autumn"] > 0.5)
    r, c = int(rows[len(rows) // 2]), int(cols[len(cols) // 2])
    assert eng.legal_info(r, c, AUTUMN)["harvest_allowed"] is True
    summer = eng.legal_info(r, c, SUMMER)
    assert summer["harvest_allowed"] is False and "otoño" in summer["label"]
    assert np.all(eng.legal_grid(SUMMER)[rows, cols] == 0)
    assert is_autumn("2026-09-22") and is_autumn("2026-12-21")
    assert not is_autumn("2026-09-21") and not is_autumn("2026-12-22")


def test_no_sector_is_recommended_where_picking_is_prohibited(engines):
    for zone in load_zones_config():
        eng = engines[zone]
        for day in (AUTUMN, SUMMER):
            for s in eng.get_summary(species="edulis", target_date=day)["top_sectors"]:
                point = eng.inspect_point(s["lon"], s["lat"], species="edulis", target_date=day)
                assert point["legal"]["harvest_allowed"], (zone, day, s)


def test_other_zones_do_not_claim_to_be_guadarrama(engines):
    for zone in ("soria_urbion", "avila_gredos"):
        eng = engines[zone]
        for r, c in np.argwhere(eng.legal_grid(AUTUMN) == 0)[::97]:
            info = eng.legal_info(int(r), int(c), AUTUMN)
            assert "Guadarrama" not in info["label"] and "guadarrama" not in info["permit_url"]


@pytest.mark.parametrize("zone, lon, lat, allowed, text", [
    ("avila_gredos", -4.600, 40.380, False, "Iruelas"),
    ("avila_gredos", -4.529, 40.378, True, "El Tiemblo"),
    ("avila_gredos", -4.5914, 40.3409, True, "Casillas"),
    ("soria_urbion", -2.848, 42.000, False, "Urbión"),  # Laguna Negra
    ("soria_urbion", -2.863, 41.945, True, "Pinares de Urbión"),
    ("soria_pinar_grande", -2.904, 41.829, True, "Montes de Soria"),
])
def test_castilla_y_leon_places(engines, zone, lon, lat, allowed, text):
    legal = _legal(engines, zone, lon, lat)["legal"]
    assert legal["harvest_allowed"] is allowed and text in legal["label"], legal["label"]


def test_micocyl_permit_is_not_valid_in_el_tiemblo(engines):
    legal = _legal(engines, "avila_gredos", -4.529, 40.378)["legal"]
    permit = {"coto_name": "Micocyl Gredos AV-50.003", "valid_from": "2026-09-01", "valid_to": "2026-12-31"}
    assert _access(legal, permit)["status"] != "authorized"


def test_contours_name_the_real_authority(engines):
    names = {f["properties"]["name"]: f["properties"] for f in engines["sierra_rincon"].get_cotos_geojson()["features"]}
    hayedo = names["Montejo de la Sierra (Hayedo) (Prohibido)"]
    assert hayedo["kind"] == "prohibited"
    assert abs(hayedo["label_lon"] + 3.503) < 0.02 and abs(hayedo["label_lat"] - 41.118) < 0.02
    lozoya = {f["properties"]["name"] for f in engines["guadarrama_lozoya"].get_cotos_geojson()["features"]}
    assert {"Coto Rascafría", "Coto Rascafría (solo en otoño)", "Coto Lozoya"} <= lozoya


@pytest.mark.parametrize("coto_name, valid", [
    ("Coto Micológico de Rascafría", True),
    ("Coto Micológico de Miraflores", False),
    ("Permiso Sierra de Guadarrama", False),
])
def test_only_the_issuing_town_permit_is_valid(engines, coto_name, valid):
    legal = _legal(engines, "guadarrama_lozoya", -3.8515, 40.8480)["legal"]
    permit = {"coto_name": coto_name, "municipality": "", "notes": "Valle del Lozoya, Rascafría",
              "valid_from": "2026-09-01", "valid_to": "2026-12-31", "code": "X"}
    res = _access(legal, permit)
    assert (res["status"] == "authorized") is valid


def test_public_forest_without_listed_coto_never_validates_a_permit(engines):
    eng = engines["guadarrama_lozoya"]
    r, c = np.argwhere(eng.static["legal_ref"] > 1000)[0]
    legal = eng.legal_info(int(r), int(c), AUTUMN)
    permit = {"coto_name": f"Coto de {legal['municipality']}", "valid_from": "2026-09-01", "valid_to": "2026-12-31"}
    assert _access(legal, permit)["status"] != "authorized"


def test_official_layer_is_present_for_every_zone():
    for zone in load_zones_config():
        assert (DATA_DIR / "zones" / zone / "legal.npz").exists()


def test_legal_layer_tile_is_filled_not_only_outlined():
    """Every cell must show its legal colour, so the map matches its legend."""
    import numpy as np
    from boletus_madrid.model.engine import MultiZoneEngine

    eng = MultiZoneEngine().engines["avila_gredos"]
    rgba = eng._render_layer_rgba("legal", 12, 1996, 1545, target_date="2026-10-20")
    _, row, col = eng._tile_overlap_mask(12, 1996, 1545)
    inside = (row >= 0) & (row <= eng.grid.height - 1) & (col >= 0) & (col <= eng.grid.width - 1)
    assert inside.any()
    assert np.all(rgba[inside, 3] > 0) and np.all(rgba[~inside, 3] == 0)


def test_no_legacy_synthetic_unverified_bans_remain(engines):
    """Legacy synthetic pilot_data bans (REF_UNVERIFIED_BAN=904) must not remain in any legal.npz."""
    for zone in load_zones_config():
        lref = np.load(DATA_DIR / "zones" / zone / "legal.npz")["legal_ref"]
        assert not np.any(lref == 904), zone
    # Old synthetic Montejo circle center in Guadalajara is no longer falsely prohibited
    assert _legal(engines, "sierra_rincon", -3.4950, 41.1120)["legal"]["harvest_allowed"] is True
    # Pilot legal.npz matches guadarrama_lozoya exactly
    loz = np.load(DATA_DIR / "zones" / "guadarrama_lozoya" / "legal.npz")
    pil = np.load(DATA_DIR / "pilot_guadarrama" / "legal.npz")
    for k in loz.files:
        np.testing.assert_array_equal(pil[k], loz[k])


def test_autumn_only_point_is_tagged_in_cotos_geojson(engines):
    """(40.92567, -3.91924) in Lozoya Uso Restringido B must be inside an autumn_only=True contour."""
    from matplotlib.path import Path as MplPath

    fc = engines["guadarrama_lozoya"].get_cotos_geojson()
    assert all("autumn_only" in f["properties"] for f in fc["features"])
    lon, lat = -3.91924, 40.92567
    matched = []
    for feat in fc["features"]:
        geom = feat["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            if MplPath(poly[0]).contains_point((lon, lat)) and not any(
                MplPath(h).contains_point((lon, lat)) for h in poly[1:]
            ):
                matched.append(feat["properties"])
    assert any(p["autumn_only"] is True and p["kind"] == "coto" for p in matched), matched


def test_narrow_madrid_prohibited_areas_preserved_in_cotos_geojson(engines):
    """Skipping 3x3 erosion and lowering min_area_px must keep >95% of prohibited Madrid pixels covered."""
    from matplotlib.path import Path as MplPath
    from boletus_madrid.geo.crs import utm30n_to_wgs84

    for zone in ("guadarrama_lozoya", "alto_guadarrama"):
        eng = engines[zone]
        lz = np.rint(eng.static["legal_zone"]).astype(int)
        gx, gy = eng.grid.meshgrid_xy()
        glon, glat = utm30n_to_wgs84(gx, gy)
        pts = np.column_stack([glon.ravel(), glat.ravel()])
        in_red = np.zeros(len(pts), dtype=bool)
        for feat in eng.get_cotos_geojson()["features"]:
            if feat["properties"]["kind"] != "prohibited":
                continue
            geom = feat["geometry"]
            polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
            for poly in polys:
                m = MplPath(poly[0]).contains_points(pts)
                for h in poly[1:]:
                    m &= ~MplPath(h).contains_points(pts)
                in_red |= m
        prohib = (lz == 0).ravel()
        coverage = float((prohib & in_red).sum()) / float(prohib.sum())
        assert coverage > 0.95, (zone, round(coverage, 4))

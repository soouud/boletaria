"""Known places must have the right legal status: a mistake here can get a user fined."""

import numpy as np
import pytest

from boletus_madrid.config import DATA_DIR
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
    for zone in ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "segovia_montes"):
        eng = engines[zone]
        for day in (AUTUMN, SUMMER):
            for s in eng.get_summary(species="edulis", target_date=day)["top_sectors"]:
                point = eng.inspect_point(s["lon"], s["lat"], species="edulis", target_date=day)
                assert point["legal"]["harvest_allowed"], (zone, day, s)


def test_other_zones_do_not_claim_to_be_guadarrama(engines):
    for zone in ("soria_urbion", "avila_gredos"):
        eng = engines[zone]
        r, c = np.argwhere(eng.legal_grid(AUTUMN) == 0)[0]
        assert "Guadarrama" not in eng.legal_info(int(r), int(c), AUTUMN)["label"]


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


def test_official_layer_is_present_for_covered_zones():
    for zone in ("guadarrama_lozoya", "alto_guadarrama", "sierra_rincon", "segovia_montes"):
        assert (DATA_DIR / "zones" / zone / "legal.npz").exists()

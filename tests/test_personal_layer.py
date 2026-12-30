"""A user's findings change their own map, and nobody else's."""

import math

import numpy as np
import pytest

from boletus_madrid.api.server import create_app
from boletus_madrid.config import load_pilot_config
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore, findings_key, findings_version, use_findings

LON, LAT = -3.84, 40.89
DAY = "species=edulis&date=2026-10-18&scenario=dry_windy&live=false"
PIN = {"species": "edulis", "lon": LON, "lat": LAT, "date": "2026-10-16", "found": True}


def _tile(z=13):
    n = 2 ** z
    lat = math.radians(LAT)
    return f"{z}/{int((LON + 180) / 360 * n)}/{int((1 - math.asinh(math.tan(lat)) / math.pi) / 2 * n)}"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("BOLETARIA_INVITE_ONLY", "0")
        mp.setenv("BOLETARIA_JWT_SECRET", "solo-para-pruebas")
        folder = tmp_path_factory.mktemp("personal")
        cfg = load_pilot_config()
        cfg.resolution_m = 150.0
        save_raster_stack(folder / "pilot", *build_pilot_static_layers(cfg))
        store = FindingsStore(db_path=folder / "findings.db")
        engine = BoletusEngine(pilot_dir=folder / "pilot", cfg=cfg, findings_store=store)
        app = create_app(engine=engine, findings_store=store, account_path=folder / "account.json")
        app.engine = engine
        yield app


class User:
    count = 0

    def __init__(self, app):
        User.count += 1
        self.client = app.test_client(use_cookies=False)
        res = self.client.post("/api/auth/register", json={"adult": True,
            "email": f"u{User.count}@example.com", "password": "clave-de-prueba", "name": "U"})
        self.auth = {"Authorization": f"Bearer {res.get_json()['access_token']}"}

    def get(self, url):
        return self.client.get(url, headers=self.auth)

    def score(self, day=DAY):
        return self.get(f"/api/inspect?lon={LON}&lat={LAT}&{day}").get_json()["scores"]["final_suitability_pct"]

    def save(self, **changes):
        res = self.client.post("/api/findings", json={**PIN, **changes}, headers=self.auth)
        assert res.status_code == 201
        return res.get_json()["id"]

    def version(self):
        return self.get("/api/findings").get_json()["personal_version"]

    def tile(self, version=None, layer="suitability"):
        return self.get(f"/tiles/layer/{layer}/{_tile()}.png?{DAY}" + (f"&pm={version}" if version else ""))


def test_a_finding_changes_the_map_of_its_owner_only(app):
    ana, beto = User(app), User(app)
    before = ana.score()
    shared_tile = beto.tile().data
    pin = ana.save()

    assert ana.score() > before
    assert beto.score() == before
    assert app.test_client().get(f"/api/inspect?lon={LON}&lat={LAT}&{DAY}").get_json()["scores"][
        "final_suitability_pct"] == before

    mine = ana.tile(ana.version())
    assert mine.data != shared_tile and mine.headers["Cache-Control"] == "private, max-age=300"
    assert beto.tile().data == shared_tile

    # In every other screen that shows it, too
    for url in ("/api/summary?", "/api/forecast?days=3&", "/api/improving_sectors?days=3&"):
        assert beto.get(url + DAY).status_code == ana.get(url + DAY).status_code == 200
    point = f"/api/forecast?days=3&lon={LON}&lat={LAT}&{DAY}"
    assert ana.get(point).get_json()["days"] != beto.get(point).get_json()["days"]

    assert ana.client.delete(f"/api/findings/{pin}", headers=ana.auth).status_code == 200
    assert ana.score() == before and ana.version() == ""


def test_an_address_never_means_two_maps(app):
    """Browsers keep tiles by address, and two accounts can share a computer."""
    ana, beto = User(app), User(app)
    shared = beto.tile().data
    ana.save()
    version = ana.version()
    assert ana.tile().data == shared  # no tag, no personal map, even for its owner
    personal = ana.tile(version).data
    assert personal != shared

    stolen = beto.tile(version)
    assert stolen.data == shared and stolen.headers["Cache-Control"] == "no-store"
    anonymous = app.test_client().get(f"/tiles/layer/suitability/{_tile()}.png?{DAY}&pm={version}")
    assert anonymous.data == shared and anonymous.headers["Cache-Control"] == "no-store"

    # Once the new findings are known, an old tag shows them and is not kept
    ana.save(lon=LON + 0.004)
    assert ana.version() != version
    old = ana.tile(version)
    assert old.data not in (shared, personal) and old.headers["Cache-Control"] == "no-store"


def test_finding_mutation_immediately_invalidates_tile_cache(app):
    """Deleting a finding must invalidate the server's per-user cache even before GET /api/findings."""
    ana = User(app)
    shared = ana.tile().data
    pin = ana.save()
    version = ana.version()
    personal = ana.tile(version)
    assert personal.data != shared and personal.headers["Cache-Control"] == "private, max-age=300"

    assert ana.client.delete(f"/api/findings/{pin}", headers=ana.auth).status_code == 200
    after_delete = ana.tile(version)
    assert after_delete.data == shared and after_delete.headers["Cache-Control"] == "no-store"


def test_what_everybody_shares_ignores_findings(app, monkeypatch):
    ana, beto = User(app), User(app)
    month = "/api/account/calendar?year=2026&month=10&species=edulis&zone=guadarrama_lozoya&live=false"
    days = lambda user: [d["suitability_pct"] for d in user.get(month).get_json()["days"]]
    ana.save(date="2026-10-10")
    assert ana.score() > beto.score()
    # The calendar saves its percentages for every user
    assert days(ana) == days(beto)

    # Recolector+ sends its best spots to Gemini: a private spot must not become one of them
    seen = {}
    real = type(app.engine).get_summary

    def spy(self, *args, **kwargs):
        seen["boost"] = float(np.max(np.abs(self.evaluate(
            kwargs["species"], kwargs["target_date"], kwargs["scenario"], kwargs["use_live_weather"],
        )["findings_boost_pct"])))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(type(app.engine), "get_summary", spy)
    res = ana.client.post("/api/recolector/daily-brief", headers=ana.auth, json={
        "zone": "guadarrama_lozoya", "species": "edulis", "date": "2026-10-18", "scenario": "dry_windy", "live": False})
    assert res.status_code == 200 and seen == {"boost": 0.0}


def test_findings_only_affect_their_species_and_absences_lower(app):
    ana = User(app)
    before = ana.score()
    ana.save(species="aereus")
    assert ana.score() == before
    wet = DAY.replace("dry_windy", "autumn_bloom")
    before = ana.score(wet)
    ana.save(found=False)
    assert ana.score(wet) < before


def test_keys_come_from_the_findings_and_hide_the_coordinates():
    rec = {**PIN, "id": 7}
    assert findings_key([]) is None and findings_version("ana", []) == ""
    assert findings_key([rec]) == findings_key([dict(rec, id=9)]) != findings_key([dict(rec, lat=40.9)])
    # The tag in the address is the same wherever the spot is: it cannot be used to look for it
    assert findings_version("ana", [rec]) == findings_version("ana", [dict(rec, lat=41.5)])
    assert findings_version("ana", [rec]) != findings_version("beto", [rec])


def test_the_shared_result_is_never_modified(app):
    args = ("edulis", "2026-10-18", "dry_windy", False)
    with use_findings(None):
        shared = app.engine.evaluate(*args)
        copy = {k: np.array(v) for k, v in shared.items()}
    with use_findings([PIN]):
        assert float(app.engine.evaluate(*args)["findings_boost_pct"].max()) > 1.0
    with use_findings(None):
        again = app.engine.evaluate(*args)
    for k, v in copy.items():
        assert np.array_equal(v, again[k], equal_nan=np.asarray(v).dtype.kind == "f"), k


def test_an_old_finding_does_not_bring_a_burnt_forest_back(app, monkeypatch):
    eng = app.engine
    r, c = next(zip(*np.where(eng._get_static_habitat("edulis", "solar_mid_autumn")["static_habitat"] > 0.6)))
    x, y = eng.grid.rowcol_to_xy(np.array([r]), np.array([c]))
    from boletus_madrid.geo.crs import utm30n_to_wgs84
    lon, lat = (float(v[0]) for v in utm30n_to_wgs84(x, y))
    rec = [{**PIN, "lon": lon, "lat": lat, "date": "2025-10-16"}]
    burnt = np.zeros(eng.static["dem"].shape, dtype=np.int16)
    burnt[r, c] = 2026
    nothing, fruiting = np.zeros_like(eng.static["dem"], dtype=np.float32), np.ones_like(eng.static["dem"], dtype=np.float32)
    assert eng._apply_findings_update(rec, "2026-10-18", nothing, fruiting)[2][r, c] > 0.3  # the tree map can be wrong
    monkeypatch.setitem(eng.static, "fire_year", burnt)
    assert eng._apply_findings_update(rec, "2026-10-18", nothing, fruiting)[2][r, c] == 0.0

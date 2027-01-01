"""Las comarcas montadas con scripts/build_zone.py y la gestión de permisos de Recolector+ (config/permit_rules.yaml)."""

from datetime import date
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from boletus_madrid.account.store import AccountStore, VALID_ZONES
from boletus_madrid.config import load_regional_zones, load_zones_config
from boletus_madrid.geo import legal_official
from boletus_madrid.geo.io import load_raster_stack
from boletus_madrid.model import shadow, when_blend
from boletus_madrid.model.engine import MultiZoneEngine
from boletus_madrid.recolector import context_builder, permits, places
from boletus_madrid.recolector.service import RecolectorService

ROOT = Path(__file__).resolve().parents[1]
NEW = ("cantalojas_galve", "burgos_pinares", "rioja_cameros")
WITH_FROZEN_NORMALS = ("cantalojas_galve", "burgos_pinares")
HIDDEN = tuple(z for z, c in load_zones_config(include_hidden=True).items() if c.hidden)  # built but not offered: tests/test_hidden_zones.py
RULES = yaml.safe_load((ROOT / "config/permit_rules.yaml").read_text(encoding="utf-8"))


def test_every_comarca_is_in_every_list_of_the_app():
    zones = set(load_zones_config())
    assert zones == set(VALID_ZONES) and set(NEW) == zones - set(load_regional_zones()) == set(RULES) - set(HIDDEN)
    for name in ("web/app.js", "web/index.html", "web/cuenta.html", "web/recolector.html", "web/landing.html", "web/dev.js",
                 "web/dev.html", "mobile/src/types.ts", "mobile/src/utils/offlinePacks.ts"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not [z for z in zones if z not in text], name


@pytest.mark.parametrize("zone", NEW)
def test_layers_fit_together_and_the_map_says_what_the_rules_say(zone):
    grid, st = load_raster_stack(ROOT / "data/zones" / zone, fires=False)
    for k in ("host_id", "soil_ph", "legal_zone", "legal_ref", "walk_min", "open_habitat_id"):
        assert st[k].shape == (grid.height, grid.width), k
    code, legal = np.rint(st["legal_ref"]).astype(int), np.rint(st["legal_zone"]).astype(int)
    refs, rules = legal_official.load_legal_refs(), RULES[zone]
    assert {str(c) for c in np.unique(code) if c} <= set(refs)
    for p in rules["permits"]:
        assert (code == p["ref"]).any() and (legal[code == p["ref"]] == 1).all(), p["owner"]
        assert refs[str(p["ref"])]["municipality"] == p["owner"] and refs[str(p["ref"])]["permit_tokens"]
    for kind in ("public", "private"):
        assert (legal[code == rules["general"][kind]["ref"]] == 2).all()


def test_the_codes_of_the_map_do_not_repeat():
    codes = [x["ref"] for r in RULES.values() for x in (*r["permits"], r["general"]["public"], r["general"]["private"])]
    main = json.loads((ROOT / "config/legal_refs.json").read_text(encoding="utf-8"))["refs"]
    assert len(codes) == len(set(codes)) and all(500 < c < 900 for c in codes) and not {str(c) for c in codes} & set(main)


def test_la_mierla_fire_is_on_the_map():
    grid, st = load_raster_stack(ROOT / "data/zones/cantalojas_galve")
    burnt = st["fire_year"] > 0
    assert burnt.sum() * grid.resolution_m**2 / 1e4 > 3000 and not st["host_id"][burnt].any()


def test_the_frozen_model_only_gains_what_is_normal_there():
    m = shadow.load_model()
    frozen = np.load(shadow.MODEL_PATH, allow_pickle=False)
    n = len(frozen["zones"])
    assert tuple(m["zones"][n:]) == WITH_FROZEN_NORMALS + HIDDEN
    for k in frozen.files:
        per_zone = k in ("zones", "zone_elev_m", "past_scores", "stations") or k.startswith("normal_")
        v = frozen[k]
        assert np.array_equal(m[k][:n] if per_zone else m[k], v, equal_nan=v.dtype.kind == "f"), k
    assert all(when_blend.level_in_past_year(z, "edulis", 2023, 290) is not None for z in WITH_FROZEN_NORMALS)


def test_a_comarca_never_borrows_the_permits_of_another():
    own = {g["name"] for g in context_builder.find_matching_permit_guides("¿Qué permiso necesito aquí?", "cantalojas_galve")}
    assert "Cantalojas" in own and not any("Rascafría" in n for n in own)
    assert context_builder.find_matching_permit_guides("¿Qué permiso necesito aquí?", "comarca_sin_guia") == []


# --------------------------------------------------------------------------- Recolector+ y los permisos
@pytest.fixture(scope="module")
def chat(tmp_path_factory):
    store = AccountStore(tmp_path_factory.mktemp("cuenta") / "a.json")
    for p in list(store.get_user()["permits"]):
        store.delete_permit(p["id"])
    store.add_permit(coto_name="Montes de Soria", code="MS-1", valid_from="2027-10-20", valid_to="2027-10-31")
    store.add_permit(coto_name="Permiso micológico Cantalojas", code="CAN-7", valid_from="2027-10-01", valid_to="2027-10-02")
    service = RecolectorService(MultiZoneEngine(), store)
    service._consume_chat_quota = lambda **k: ({"remaining": 9}, None)

    def ask(question: str, zone: str = "burgos_pinares") -> str:
        return service.chat(message=question, zone_id=zone, date_iso="2027-10-25", species="edulis", scenario="climatology_10y",
                            plan_override="beta", allow_llm=False)["reply"]

    return ask


@pytest.mark.parametrize("question, zone, start, inside", [
    ("¿Me vale el permiso de Montes de Soria en Neila?", "burgos_pinares", "**No: el permiso de Montes de Soria no vale en Neila", "947 395 464"),
    ("¿Me sirve el permiso de Montes de Soria en Canicosa?", "burgos_pinares", "**Sí: el permiso de Montes de Soria vale en Canicosa", ""),
    ("¿Me vale el permiso de Pinares de Urbión en Canicosa?", "burgos_pinares", "**No:", "asociacionmontesdesoria.com"),
    ("¿Con el permiso de Cantalojas puedo ir a Galve de Sorbe?", "cantalojas_galve", "**No: el permiso de Cantalojas no vale en Galve", "949 303 053"),
    ("¿Tengo permiso para Cantalojas?", "cantalojas_galve", "**No para el 25 de octubre de 2027:**", "caducó el 2 de octubre de 2027"),
    ("¿Tengo permiso para Regumiel?", "burgos_pinares", "**Sí:** tu permiso «Montes de Soria» (MS-1)", ""),
    ("¿Tengo permiso para Quintanar de la Sierra?", "burgos_pinares", "**No te hace falta permiso para Quintanar", "3 kg"),
    ("Quiero guardar mi permiso", "burgos_pinares", "**Guardar tu permiso**", "«Cuenta»"),
])
def test_direct_questions_get_a_direct_answer(chat, question, zone, start, inside):
    reply = chat(question, zone)
    assert reply.startswith(start) and inside in reply, reply[:300]


@pytest.mark.parametrize("question", ["¿Tengo permiso para La Hiruela?", "¿Con el permiso de Rascafría puedo ir a Canencia?", "¿Tengo permiso para Rabanera del Pinar?"])
def test_where_nobody_is_confirmed_it_never_sounds_like_go_ahead(chat, question):
    reply = chat(question, "guadarrama_lozoya")
    assert reply.startswith(("**No lo des por permitido", "**No:", "**Depende del punto")) and "no está confirmado quién da el permiso" in reply, reply[:300]


@pytest.mark.parametrize("question, zone", [
    ("¿Tengo permiso para el Hayedo de Montejo?", "sierra_rincon"), ("¿Me vale el permiso de Cantalojas en el Hayedo de Tejera Negra?", "cantalojas_galve")])
def test_no_permit_opens_a_closed_place(chat, question, zone):
    assert "está prohibido recolectar setas" in chat(question, zone)


def test_a_yes_never_hides_the_fire(chat):
    assert "ha ardido el" in chat("¿Tengo permiso para Albendiego?", "cantalojas_galve")
    assert "ha ardido el" in chat("¿Me vale el permiso de El Tiemblo en El Tiemblo?", "avila_gredos")


def test_my_permits_come_with_their_dates_and_where_they_are_valid(chat):
    reply = chat("¿Qué permisos tengo?")
    assert "MS-1" in reply and "CAN-7" in reply and "31 de octubre de 2027" in reply
    assert "El 25 de octubre de 2027, **no** vale" in reply and "2027-10" not in reply


def test_how_to_get_one_says_where_how_much_and_whom_to_call(chat):
    online = chat("¿Cómo saco el permiso de Cantalojas?", "cantalojas_galve")
    assert "https://www.cantalojas.es/permisos-de-setas/" in online and "5 € al día" in online and "949 303 078" in online
    demanda = chat("¿Necesito permiso en Tolbaños de Arriba?")
    assert "micocyl.es/areas/demanda-san-millan" in demanda and "Segovia" not in demanda


def test_no_permit_needed_is_said_first(chat):
    assert "Sí, y sin permiso: hasta 3 kg al día" in chat("¿Qué permiso necesito en Quintanar de la Sierra?")


def test_an_unconfirmed_owner_is_not_a_yes(chat):
    assert "No lo des por permitido" in chat("¿Puedo ir a Rabanera del Pinar?")


def test_what_counts_as_a_question_about_my_permits():
    assert permits.read("¿Me vale el permiso de Montes de Soria en Neila?")["kind"] == "covers"
    assert permits.read("¿Cuándo caduca mi permiso?")["kind"] == "wallet"
    assert permits.read("Enséñame mis permisos")["kind"] == "wallet"
    for other in ("¿Cuál es la mejor ubicación y puedo acceder con mis permisos?", "¿Cómo saco mi permiso de Neila?", "¿Cuánto cuesta el permiso de Galve?", "¿Hay setas en Neila?", "¿Necesito permiso en Neila?"):
        assert permits.read(other) is None, other


def test_an_empty_wallet_and_an_expired_permit():
    today = date(2027, 10, 25)
    assert "No tienes ningún permiso guardado" in permits.wallet([], today, today.isoformat())
    demo = [{"coto_name": "Rascafría", "is_demo": True}]
    assert "no valen en el monte" in permits.wallet(demo, today, today.isoformat())
    old = [{"coto_name": "Neila", "code": "N", "valid_to": "2027-10-01"}, {"coto_name": "Neila", "code": "M", "valid_to": "2027-10-25"}]
    text = permits.wallet(old, today, today.isoformat())
    assert "caducó el 1 de octubre de 2027" in text and "hoy es el último día" in text


def test_the_two_sources_of_montes_de_soria_agree():
    """Su asociación dice que el permiso vale en PMSO-50001, SO-50002 y SO-50003."""
    refs = legal_official.load_legal_refs().values()
    for code in ("PMSO-50001", "SO-50002", "SO-50003"):
        found = [r for r in refs if code in r["label"]]
        assert found and all("montes de soria" in r["permit_tokens"] for r in found), code


def test_blind_sheet_answers_are_balanced():
    d = json.loads((ROOT / "data/validation/cantalojas_hoja_a_ciegas.json").read_text(encoding="utf-8"))["parajes"]
    assert [p["n"] for p in d] == list(range(1, 13)) and sum(p["mapa"] == "buena" for p in d) == 6


def test_places_of_the_new_comarcas_are_known():
    for text, zone in (
        ("setas en Vilviestre del Pinar", "burgos_pinares"),
        ("setas en Condemios de Arriba", "cantalojas_galve"),
        ("setas en Villoslada de Cameros", "rioja_cameros"),
    ):
        assert places.find_places(text, "guadarrama_lozoya")[0]["z"] == zone
    assert places.find_province("setas en Burgos", load_zones_config()) == ("Burgos", ("burgos_pinares",))
    assert places.find_province("setas en La Rioja", load_zones_config()) == ("La Rioja", ("rioja_cameros",))

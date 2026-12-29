"""Unit tests for 6-species backend contract, API metadata, Recolector+ species NLP, memory & legal cues."""

from __future__ import annotations

from datetime import date
import importlib.util
from pathlib import Path

import pytest

from boletus_madrid.account import AccountStore
from boletus_madrid.account.store import VALID_SPECIES
from boletus_madrid.api.server import create_app
from boletus_madrid.config import PROJECT_ROOT, load_pilot_config, load_species_profiles
from boletus_madrid.geo.io import save_raster_stack
from boletus_madrid.geo.pilot_data import build_pilot_static_layers
from boletus_madrid.model.engine import BoletusEngine
from boletus_madrid.model.findings import FindingsStore
from boletus_madrid.recolector import memory as chat_memory, places
from boletus_madrid.recolector.context_builder import evaluate_permit_access
from boletus_madrid.recolector.service import RecolectorService
from boletus_madrid.recolector.species_nlp import (
    SPECIES_STOPWORDS,
    resolve_species_from_text,
    species_legal_cue,
)


def _make_engine(tmp_path: Path):
    cfg = load_pilot_config()
    cfg.resolution_m = 150.0
    pilot_dir = tmp_path / "pilot"
    grid, layers = build_pilot_static_layers(cfg)
    save_raster_stack(pilot_dir, grid, layers)
    store = FindingsStore(db_path=tmp_path / "findings.db")
    eng = BoletusEngine(pilot_dir=pilot_dir, cfg=cfg, findings_store=store)
    return eng, store


def test_valid_species_contains_all_six():
    assert VALID_SPECIES == (
        "edulis",
        "pinophilus",
        "aereus",
        "reticulatus",
        "niscalo",
        "cardo",
    )


@pytest.mark.parametrize(
    "query,expected",
    [
        ("¿Hay níscalos en Soria?", "niscalo"),
        ("Busco mízcalos en los pinares de Ávila", "niscalo"),
        ("¿Salen robellones este finde?", "niscalo"),
        ("¿Qué tal el rebollón en Guadarrama?", "niscalo"),
        ("Temporada de rovelló o guíscanos", "niscalo"),
        ("Lactarius deliciosus y L. sanguifluus", "niscalo"),
        ("¿Salen setas de cardo en Segovia?", "cardo"),
        ("Busco seta de cardo en pastizales", "cardo"),
        ("¿Hay Pleurotus eryngii en abril?", "cardo"),
        ("Gírgola de panical en primavera", "cardo"),
        ("¿Hay cardos para recoger en Segovia?", "cardo"),
        ("¿Cómo va el hongo blanco / calabaza?", "edulis"),
        ("¿Hay pinícola o hongo rojo?", "pinophilus"),
        ("Busco hongo negro (suro / bronceado)", "aereus"),
        ("¿Salen hongos de verano aestivalis?", "reticulatus"),
        # Place-name false-positive guards & generic queries
        ("Voy al Cerro del Cardo mañana", None),
        ("¿Qué tal El Cardo?", None),
        ("Hola buenas tardes", None),
    ],
)
def test_resolve_species_from_text(query, expected):
    assert resolve_species_from_text(query) == expected


def test_places_stopwords_prevent_species_toponym_collision():
    for tok in ("niscalos", "mizcalo", "robellones", "cardo", "pleurotus", "eryngii", "lactarius"):
        assert tok in SPECIES_STOPWORDS
        assert tok in places._STOPWORDS
        assert tok in places._COMMON

    found = places.find_places("¿Hay setas de cardo o níscalos en Rascafría?", "guadarrama_lozoya")
    assert found
    assert "rascafria" in places.norm_text(found[0]["n"])

    # Pure species query with no real place name must NOT invent a place
    assert places.find_places("¿Hay setas de cardo o robellones?", "guadarrama_lozoya") == []


def test_classify_intent_routes_species_queries_as_field_not_greeting():
    for q in (
        "¿Hay níscalos?",
        "Hola, ¿hay níscalos?",
        "¿Salen setas de cardo en Segovia?",
        "Buenas, ¿qué tal los robellones?",
        "¿Hay Pleurotus eryngii?",
        "¿Salen mízcalos?",
    ):
        intent = RecolectorService._classify_intent(q, None)
        assert intent != "greeting", f"Query {q!r} wrongly classified as greeting"


def test_memory_persists_species_and_selected_species_roundtrip():
    mem = chat_memory.Memory(
        zone="soria_pinar_grande",
        species="niscalo",
        selected_species="edulis",
        intent="general",
        day=date(2026, 10, 18),
        selected=date(2026, 10, 18),
        question="¿Hay níscalos en Soria?",
    )
    dumped = chat_memory.dump(mem)
    assert dumped["species"] == "niscalo"
    assert dumped["selected_species"] == "edulis"

    restored = chat_memory.load(dumped)
    assert restored is not None
    assert restored.species == "niscalo"
    assert restored.selected_species == "edulis"
    assert restored.zone == "soria_pinar_grande"


def test_recolector_chat_remembers_species_across_followup(tmp_path):
    eng, _ = _make_engine(tmp_path)
    acc = AccountStore(account_path=tmp_path / "account.json")
    svc = RecolectorService(
        engine=eng,
        account_store=acc,
        usage_path=tmp_path / "usage.json",
    )

    # Turn 1: user asks explicitly about pinophilus while UI dropdown still sends edulis
    r1 = svc.chat(
        message="¿Cómo está el pinícola hoy en la comarca?",
        zone_id="guadarrama_lozoya",
        date_iso="2026-10-18",
        species="edulis",
        allow_llm=False,
    )
    assert r1["context_summary"]["species"] == "pinophilus"
    assert r1["memory"]["species"] == "pinophilus"
    assert r1["memory"]["selected_species"] == "edulis"

    # Turn 2: follow-up «¿Y el domingo?» keeps pinophilus even though UI dropdown still passes edulis
    r2 = svc.chat(
        message="¿Y el domingo?",
        zone_id="guadarrama_lozoya",
        date_iso="2026-10-18",
        species="edulis",
        allow_llm=False,
        memory=r1["memory"],
    )
    assert r2["context_summary"]["species"] == "pinophilus"
    assert r2["memory"]["species"] == "pinophilus"

    # Turn 3: user explicitly changes UI dropdown to aereus -> respects the new dropdown selection
    r3 = svc.chat(
        message="¿Cómo está hoy?",
        zone_id="guadarrama_lozoya",
        date_iso="2026-10-18",
        species="aereus",
        allow_llm=False,
        memory=r2["memory"],
    )
    assert r3["context_summary"]["species"] == "aereus"


def test_species_legal_cues_and_permit_access():
    # Níscalo: 4 cm minimum cap + anti-raking
    nis_cue = species_legal_cue("niscalo", legal_zone_id=2)
    assert "4 cm" in nis_cue
    assert "rastrill" in nis_cue.lower()

    # Seta de cardo on free/private pasture (zone_id == 2): 3 cm + landowner permission
    cardo_access = evaluate_permit_access(
        {"zone_id": 2, "label": "Sin coto conocido"},
        zone_id="segovia_montes",
        zone_name="Montes de Segovia",
        target_date_iso="2026-04-18",
        user_permits=[],
        species="cardo",
    )
    assert cardo_access["status"] == "free_access"
    assert "3 cm" in cardo_access["detail_es"]
    assert "propietario" in cardo_access["detail_es"].lower() or "dueño" in cardo_access["detail_es"].lower()

    # Prohibited zone (zone_id == 0) stays strictly prohibited for all species
    proh_access = evaluate_permit_access(
        {"zone_id": 0, "label": "Parque Nacional", "municipality": "PNSG"},
        zone_id="guadarrama_lozoya",
        zone_name="Valle del Lozoya",
        target_date_iso="2026-10-18",
        user_permits=[],
        species="niscalo",
    )
    assert proh_access["status"] == "prohibited"
    assert proh_access["can_access"] is False
    assert species_legal_cue("niscalo", legal_zone_id=0) == ""
    assert species_legal_cue("cardo", legal_zone_id=0) == ""


def test_api_species_exposes_enriched_metadata(tmp_path):
    eng, store = _make_engine(tmp_path)
    app = create_app(engine=eng, findings_store=store, account_path=tmp_path / "account.json")
    client = app.test_client()

    resp = client.get("/api/species")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "edulis" in data

    for sp_id, meta in data.items():
        for field in (
            "scientific_name",
            "common_name",
            "group",
            "guild",
            "season_months",
            "season_label",
            "validation_stage",
            "min_cap_cm",
            "legal_note",
            "common_aliases",
        ):
            assert field in meta, f"Missing {field!r} in /api/species[{sp_id!r}]"
        assert meta["group"] in ("boletus", "otras_setas")
        assert isinstance(meta["season_months"], list)
        assert isinstance(meta["common_aliases"], list)


def test_sync_weather_store_default_species_matches_profiles():
    script_path = PROJECT_ROOT / "scripts" / "sync_weather_store.py"
    spec = importlib.util.spec_from_file_location("sync_weather_store_mod", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._default_species_list() == list(load_species_profiles().keys())

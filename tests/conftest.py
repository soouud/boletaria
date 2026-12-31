"""The suite must never touch the real weather history: some tests feed invented weather to a live engine."""

import numpy as np
import pytest

from boletus_madrid.config import use_madrid_time
from boletus_madrid.model import engine
from boletus_madrid.recolector import RecolectorService
from boletus_madrid.vision import IBERIAN_CLASSES
from boletus_madrid.weather import store

use_madrid_time()  # like the server, and before any test module asks what day it is


@pytest.fixture(scope="session", autouse=True)
def _temporary_weather_db(tmp_path_factory):
    # Session scope: engines built by module fixtures open the database before any per-test fixture runs
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(store, "DEFAULT_WEATHER_DB", tmp_path_factory.mktemp("weather") / "weather_history.db")
        yield


@pytest.fixture(scope="session", autouse=True)
def _never_the_real_supabase():
    # A developer with production keys in the shell must not write test users to the real project
    with pytest.MonkeyPatch.context() as mp:
        for name in ("BOLETARIA_STORAGE_BACKEND", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
            mp.delenv(name, raising=False)
        yield


@pytest.fixture(autouse=True)
def _weather_services_start_available():
    # One test with the network down must not leave the next ones without it
    engine.AEMET_PAUSE.clear()
    engine.OPEN_METEO_PAUSE.clear()


@pytest.fixture
def vision_answers(monkeypatch):
    """Photos get a fixed answer: B. edulis. The network and its service have their own tests."""
    n = len(IBERIAN_CLASSES)
    monkeypatch.setattr(RecolectorService, "_predict_via_vision_service", lambda self, image: (
        np.array([0.8] + [0.2 / (n - 1)] * (n - 1)), np.zeros(n), "v2.0"))

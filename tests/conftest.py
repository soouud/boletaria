"""The suite must never touch the real weather history: some tests feed invented weather to a live engine."""

import pytest

from boletus_madrid.weather import store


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

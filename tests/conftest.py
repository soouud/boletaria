"""The suite must never touch the real weather history: some tests feed invented weather to a live engine."""

import pytest

from boletus_madrid.weather import store


@pytest.fixture(scope="session", autouse=True)
def _temporary_weather_db(tmp_path_factory):
    # Session scope: engines built by module fixtures open the database before any per-test fixture runs
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(store, "DEFAULT_WEATHER_DB", tmp_path_factory.mktemp("weather") / "weather_history.db")
        yield

import os
import secrets
from collections.abc import Iterator

import pytest

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.logging import configure_logging

SETTINGS_VARIABLES = tuple(name.upper() for name in Settings.model_fields)
TEST_JWT_SECRET_KEY = secrets.token_urlsafe(48)

Settings.model_config["env_file"] = None
for variable in SETTINGS_VARIABLES:
    os.environ.pop(variable, None)
os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET_KEY
get_settings.cache_clear()


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for variable in SETTINGS_VARIABLES:
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET_KEY)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def restored_logging() -> Iterator[None]:
    yield
    configure_logging("INFO")

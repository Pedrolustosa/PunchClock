import pytest
from pydantic import ValidationError

from punch_clock.core.config import (
    PUBLISHED_ADMIN_PASSWORD,
    PUBLISHED_JWT_SECRET_KEY,
    Settings,
)

JWT_SECRET_KEY = "a-private-signing-key-for-the-tests"


@pytest.fixture(autouse=True)
def clear_environment(monkeypatch) -> None:
    for name in ("JWT_SECRET_KEY", "SEED_ADMIN_PASSWORD"):
        monkeypatch.delenv(name, raising=False)


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_jwt_secret_key_is_required() -> None:
    with pytest.raises(ValidationError, match="jwt_secret_key"):
        settings()


@pytest.mark.parametrize("key", ["", "short", PUBLISHED_JWT_SECRET_KEY])
def test_weak_or_published_jwt_secret_key_is_rejected(key: str) -> None:
    with pytest.raises(ValidationError, match="jwt_secret_key"):
        settings(jwt_secret_key=key)


@pytest.mark.parametrize("password", [None, "", "   "])
def test_admin_password_is_optional(password: str | None) -> None:
    current = settings(jwt_secret_key=JWT_SECRET_KEY, seed_admin_password=password)

    assert current.seed_admin_password is None


@pytest.mark.parametrize("password", ["Ab1", "lowercase123", PUBLISHED_ADMIN_PASSWORD])
def test_weak_or_published_admin_password_is_rejected(password: str) -> None:
    with pytest.raises(ValidationError, match="seed_admin_password"):
        settings(jwt_secret_key=JWT_SECRET_KEY, seed_admin_password=password)


def test_secrets_are_hidden_when_settings_are_printed() -> None:
    current = settings(jwt_secret_key=JWT_SECRET_KEY, seed_admin_password="Private123")

    assert JWT_SECRET_KEY not in repr(current)
    assert "Private123" not in repr(current)


def test_secrets_are_hidden_in_validation_errors() -> None:
    with pytest.raises(ValidationError) as error:
        settings(seed_admin_password="Private123", ai_api_key="private-ai-key")

    assert "Private123" not in str(error.value)
    assert "private-ai-key" not in str(error.value)

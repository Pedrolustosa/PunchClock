import secrets

import pytest
from pydantic import ValidationError

from punch_clock.core.config import Settings

DOMAIN_VARIABLES = ("ALLOW_SELF_REGISTRATION", "SELF_REGISTRATION_ALLOWED_DOMAINS")


@pytest.fixture(autouse=True)
def clear_environment(monkeypatch) -> None:
    for name in DOMAIN_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def settings(**values) -> Settings:
    return Settings(_env_file=None, jwt_secret_key=secrets.token_urlsafe(48), **values)


def test_self_registration_is_off_by_default() -> None:
    current = settings()

    assert current.allow_self_registration is False
    assert current.self_registration_allowed_domains == []


def test_domains_are_trimmed_lowercased_and_deduplicated() -> None:
    current = settings(self_registration_allowed_domains=[" Empresa.COM ", "empresa.com", "a.b.io"])

    assert current.self_registration_allowed_domains == ["empresa.com", "a.b.io"]


@pytest.mark.parametrize(
    "domain", ["@empresa.com", "rh@empresa.com", "empresa .com", "empresa", "-x.com", ""]
)
def test_malformed_domains_are_rejected(domain: str) -> None:
    with pytest.raises(ValidationError, match="self_registration_allowed_domains"):
        settings(self_registration_allowed_domains=[domain])


def test_domains_are_read_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("ALLOW_SELF_REGISTRATION", "true")
    monkeypatch.setenv("SELF_REGISTRATION_ALLOWED_DOMAINS", '["empresa.com"]')

    current = settings()

    assert current.allow_self_registration is True
    assert current.self_registration_allowed_domains == ["empresa.com"]

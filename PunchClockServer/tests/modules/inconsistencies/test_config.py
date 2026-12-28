import pytest
from pydantic import ValidationError

from punch_clock.core.config import Settings
from punch_clock.modules.inconsistencies.infrastructure.explainer_factory import (
    create_explainer,
    is_explainer_enabled,
)
from punch_clock.modules.inconsistencies.infrastructure.explainers.anthropic_explainer import (
    AnthropicExplainer,
)
from punch_clock.modules.inconsistencies.infrastructure.explainers.null_explainer import (
    NullExplainer,
)


def settings(**values) -> Settings:
    return Settings(_env_file=None, jwt_secret_key="k" * 32, **values)


def test_defaults_keep_ai_disabled(monkeypatch) -> None:
    for name in ("AI_PROVIDER", "AI_API_KEY", "AI_MODEL", "AI_TIMEOUT_SECONDS"):
        monkeypatch.delenv(name, raising=False)

    current = settings()

    assert current.ai_provider == "none"
    assert current.ai_api_key is None
    assert current.ai_model == "claude-sonnet-5-5"
    assert current.ai_timeout_seconds == 20
    assert not is_explainer_enabled(current)
    assert isinstance(create_explainer(current), NullExplainer)


def test_unknown_provider_fails_at_startup() -> None:
    with pytest.raises(ValidationError):
        settings(ai_provider="openai")


@pytest.mark.parametrize("key", [None, "", "   "])
def test_anthropic_without_key_is_disabled(key) -> None:
    current = settings(ai_provider="anthropic", ai_api_key=key)

    assert not is_explainer_enabled(current)
    assert isinstance(create_explainer(current), NullExplainer)


def test_anthropic_with_key_is_enabled_and_key_is_hidden() -> None:
    current = settings(ai_provider=" Anthropic ", ai_api_key="sk-test-hidden")

    assert current.ai_provider == "anthropic"
    assert is_explainer_enabled(current)
    assert isinstance(create_explainer(current), AnthropicExplainer)
    assert "sk-test-hidden" not in repr(current)
    assert "sk-test-hidden" not in str(current.model_dump())


@pytest.mark.parametrize("seconds", [0, 121])
def test_timeout_must_be_positive_and_bounded(seconds) -> None:
    with pytest.raises(ValidationError):
        settings(ai_timeout_seconds=seconds)

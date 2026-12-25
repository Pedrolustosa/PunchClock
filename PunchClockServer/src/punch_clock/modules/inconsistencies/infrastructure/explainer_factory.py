from punch_clock.core.config import Settings
from punch_clock.modules.inconsistencies.application.ports.finding_explainer import FindingExplainer
from punch_clock.modules.inconsistencies.infrastructure.explainers.anthropic_explainer import (
    AnthropicExplainer,
)
from punch_clock.modules.inconsistencies.infrastructure.explainers.null_explainer import (
    NullExplainer,
)

ANTHROPIC = "anthropic"


def is_explainer_enabled(settings: Settings) -> bool:
    return settings.ai_provider == ANTHROPIC and settings.ai_api_key is not None


def create_explainer(settings: Settings) -> FindingExplainer:
    if is_explainer_enabled(settings) and settings.ai_api_key is not None:
        return AnthropicExplainer(
            api_key=settings.ai_api_key,
            model=settings.ai_model,
            timeout_seconds=settings.ai_timeout_seconds,
        )
    return NullExplainer()

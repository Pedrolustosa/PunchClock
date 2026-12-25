from punch_clock.modules.inconsistencies.application.ports.finding_explainer import ExplainPayload
from punch_clock.modules.inconsistencies.domain.exceptions import ExplainerDisabledError


class NullExplainer:
    async def explain(self, prompt_payload: ExplainPayload) -> str:
        raise ExplainerDisabledError()

import httpx
from pydantic import SecretStr

from punch_clock.modules.inconsistencies.application.ports.finding_explainer import ExplainPayload
from punch_clock.modules.inconsistencies.application.services.explain_prompt import (
    build_explain_messages,
    clip_explanation,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    ExplanationUnavailableError,
)

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
MAX_TOKENS = 300


def extract_text(body: object) -> str:
    if not isinstance(body, dict):
        return ""
    blocks = body.get("content")
    if not isinstance(blocks, list):
        return ""
    return "".join(
        block["text"]
        for block in blocks
        if isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
    )


class AnthropicExplainer:
    def __init__(
        self,
        api_key: SecretStr,
        model: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def explain(self, prompt_payload: ExplainPayload) -> str:
        messages = build_explain_messages(prompt_payload)
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds, transport=self._transport
            ) as client:
                response = await client.post(
                    ANTHROPIC_MESSAGES_URL,
                    headers={
                        "x-api-key": self._api_key.get_secret_value(),
                        "anthropic-version": ANTHROPIC_VERSION,
                        "content-type": "application/json",
                    },
                    json={
                        "model": self._model,
                        "max_tokens": MAX_TOKENS,
                        "system": messages.system,
                        "messages": [{"role": "user", "content": messages.user}],
                    },
                )
                if response.status_code != httpx.codes.OK:
                    raise ExplanationUnavailableError()
                text = clip_explanation(extract_text(response.json()))
        except Exception:
            raise ExplanationUnavailableError() from None
        if not text:
            raise ExplanationUnavailableError()
        return text

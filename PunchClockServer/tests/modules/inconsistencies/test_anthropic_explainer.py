import json

import httpx
import pytest
from pydantic import SecretStr

from punch_clock.modules.inconsistencies.application.ports.finding_explainer import (
    ExplainPayload,
)
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.modules.inconsistencies.infrastructure.explainers.anthropic_explainer import (
    ANTHROPIC_MESSAGES_URL,
    ANTHROPIC_VERSION,
    AnthropicExplainer,
)
from punch_clock.shared.exceptions import ExternalServiceError

KEY = "sk-test-not-a-real-key"
PAYLOAD = ExplainPayload(
    code=InconsistencyCode.LONG_DAY, severity=Severity.HIGH, facts={"workedMinutes": 780}
)


def explainer(handler) -> AnthropicExplainer:
    return AnthropicExplainer(
        api_key=SecretStr(KEY),
        model="claude-test-model",
        timeout_seconds=5,
        transport=httpx.MockTransport(handler),
    )


async def test_success_sends_headers_model_and_returns_text() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": "  Jornada longa. "}, {"type": "x"}]},
        )

    text = await explainer(handler).explain(PAYLOAD)

    assert text == "Jornada longa."
    [request] = seen
    assert str(request.url) == ANTHROPIC_MESSAGES_URL
    assert request.headers["x-api-key"] == KEY
    assert request.headers["anthropic-version"] == ANTHROPIC_VERSION
    body = json.loads(request.content)
    assert body["model"] == "claude-test-model"
    assert body["messages"][0]["role"] == "user"
    assert "LongDay" in body["messages"][0]["content"]
    assert "780" in body["messages"][0]["content"]
    assert body["system"]


async def test_long_answer_is_truncated() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"content": [{"type": "text", "text": "y" * 900}]})

    assert len(await explainer(handler).explain(PAYLOAD)) == 600


def failing(status: int, body: object):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body)

    return handler


def timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("timed out", request=request)


def invalid_json(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=b"not json")


@pytest.mark.parametrize(
    "handler",
    [
        failing(500, {"error": {"message": f"provider-body-secret {KEY}"}}),
        failing(401, {"error": {"message": "provider-body-secret"}}),
        failing(200, {"content": []}),
        failing(200, {"content": [{"type": "text", "text": "   "}]}),
        timeout,
        invalid_json,
    ],
)
async def test_failures_raise_without_key_or_body(handler) -> None:
    with pytest.raises(ExternalServiceError) as error:
        await explainer(handler).explain(PAYLOAD)

    rendered = f"{error.value} {error.value.message} {error.value!r}"
    assert KEY not in rendered
    assert "provider-body-secret" not in rendered
    assert error.value.__cause__ is None
    assert error.value.message == "The explanation could not be generated right now."


def test_key_is_not_exposed_by_repr() -> None:
    assert KEY not in repr(explainer(failing(200, {})).__dict__)

from datetime import timedelta

import pytest

from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from punch_clock.modules.inconsistencies.application.commands.explain_finding_command import (
    ExplainFindingCommand,
)
from punch_clock.modules.inconsistencies.application.handlers.explain_finding_handler import (
    ExplainFindingHandler,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    ExplainerDisabledError,
    FindingNotFoundError,
)
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.modules.inconsistencies.infrastructure.explainers.null_explainer import (
    NullExplainer,
)
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.exceptions import ExternalServiceError
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import FakeFindingExplainer, actor_of
from tests.modules.inconsistencies.helpers import YESTERDAY, make_world, night

UNUSUAL = InconsistencyCode.UNUSUAL_HOUR


def command(world, user=None, code=UNUSUAL) -> ExplainFindingCommand:
    return ExplainFindingCommand(
        actor=actor_of(world.manager),
        user_id=(user or world.ana).id,
        work_date=YESTERDAY,
        code=code,
    )


def handler(world, explainer, enabled: bool = True) -> ExplainFindingHandler:
    return ExplainFindingHandler(
        world.service,
        explainer,
        enabled,
        world.unit_of_work,
        world.audit,
        InMemoryAttemptLimiter(1000, timedelta(hours=1), world.clock),
    )


async def test_disabled_explainer_is_rejected_without_audit() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY)]

    with pytest.raises(ExplainerDisabledError) as error:
        await handler(world, NullExplainer(), enabled=False).handle(command(world))

    assert error.value.message == "Explicação por IA não está habilitada."
    assert world.audit.events == []
    assert world.reader.reads == []


async def test_success_truncates_to_600_and_audits_without_text() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY, "23:10")]
    explainer = FakeFindingExplainer(text="  " + "x" * 700)

    result = await handler(world, explainer).handle(command(world))

    assert result.text == "x" * 600
    [payload] = explainer.payloads
    assert (payload.code, payload.severity, payload.facts) == (
        UNUSUAL,
        Severity.MEDIUM,
        {"times": "23:10"},
    )
    assert world.unit_of_work.commits == 1
    [event] = world.audit.events
    assert event.action == AuditAction.INCONSISTENCY_EXPLAINED
    assert event.details["outcome"] == "Succeeded"
    assert "x" * 10 not in str(event.details)


async def test_failure_raises_and_still_audits() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY)]

    with pytest.raises(ExternalServiceError) as error:
        await handler(world, FakeFindingExplainer(fail=True)).handle(command(world))

    assert error.value.message == "Não foi possível gerar a explicação agora."
    assert world.unit_of_work.commits == 1
    [event] = world.audit.events
    assert event.details["outcome"] == "Failed"


async def test_blank_answer_is_a_failure() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY)]

    with pytest.raises(ExternalServiceError):
        await handler(world, FakeFindingExplainer(text="   ")).handle(command(world))

    assert [event.details["outcome"] for event in world.audit.events] == ["Failed"]


async def test_unexpected_provider_error_becomes_external_service_error() -> None:
    class Broken:
        async def explain(self, prompt_payload) -> str:
            raise RuntimeError("secret-body sk-ant-123")

    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY)]

    with pytest.raises(ExternalServiceError) as error:
        await handler(world, Broken()).handle(command(world))

    assert "sk-ant" not in str(error.value)
    assert error.value.__cause__ is None
    assert len(world.audit.events) == 1


async def test_missing_finding_does_not_call_the_provider() -> None:
    world = make_world()
    world.reader.days = [night(world.ana.id, YESTERDAY)]
    explainer = FakeFindingExplainer()

    with pytest.raises(FindingNotFoundError):
        await handler(world, explainer).handle(command(world, code=InconsistencyCode.LONG_DAY))

    assert explainer.payloads == []
    assert world.audit.events == []


async def test_outside_the_team_does_not_call_the_provider() -> None:
    world = make_world()
    world.reader.days = [night(world.beto.id, YESTERDAY)]
    explainer = FakeFindingExplainer()

    with pytest.raises(NotInTeamError):
        await handler(world, explainer).handle(command(world, user=world.beto))

    assert explainer.payloads == []
    assert world.audit.events == []

from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.requests.decide_adjustment_request import (
    ApproveAdjustmentRequest,
    RejectAdjustmentRequest,
)
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    CannotDecideOwnAdjustmentError,
    InvalidAdjustmentError,
)
from tests.fakes import admin_actor
from tests.modules.adjustments.decision_helpers import (
    ADMIN,
    DecisionScenario,
    add_exit,
    partial_day,
)
from tests.modules.adjustments.helpers import NOW


def reject(request_id, note: str = "Sem comprovação") -> RejectAdjustmentCommand:
    return RejectAdjustmentCommand(adjustment_id=request_id, actor=admin_actor(ADMIN.id), note=note)


async def test_reject_records_decision_without_touching_punches() -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day(), [request])
    before = scenario.punches.snapshot()

    result = await scenario.reject_handler().handle(reject(request.id, "  Sem comprovação  "))

    stored = scenario.adjustments.requests[request.id]
    assert stored.status == AdjustmentStatus.REJECTED
    assert stored.decided_by == ADMIN.id
    assert stored.decided_at == NOW
    assert stored.decision_note == "Sem comprovação"
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 1
    assert result.decided_by_name == ADMIN.full_name
    assert result.decision_note == "Sem comprovação"


@pytest.mark.parametrize("note", ["", "  ", "ab"])
async def test_reject_requires_note(note: str) -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day(), [request])

    with pytest.raises(InvalidAdjustmentError):
        await scenario.reject_handler().handle(reject(request.id, note))

    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.PENDING
    assert scenario.unit_of_work.commits == 0


async def test_admin_cannot_reject_own_request() -> None:
    request = add_exit(user_id=ADMIN.id)
    scenario = DecisionScenario(partial_day(ADMIN.id), [request])

    with pytest.raises(CannotDecideOwnAdjustmentError):
        await scenario.reject_handler().handle(reject(request.id))

    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.PENDING


async def test_reject_already_decided_fails() -> None:
    request = add_exit(status=AdjustmentStatus.APPROVED)
    scenario = DecisionScenario(partial_day(), [request])

    with pytest.raises(AdjustmentNotPendingError):
        await scenario.reject_handler().handle(reject(request.id))

    assert scenario.unit_of_work.commits == 0


async def test_reject_unknown_is_not_found() -> None:
    with pytest.raises(AdjustmentNotFoundError):
        await DecisionScenario().reject_handler().handle(reject(uuid4()))


@pytest.mark.parametrize("note", [None, "", "   "])
def test_approve_request_turns_empty_note_into_none(note: str | None) -> None:
    assert ApproveAdjustmentRequest.model_validate({"note": note}).note is None


def test_approve_request_trims_and_limits_note() -> None:
    assert ApproveAdjustmentRequest.model_validate({"note": "  ok  "}).note == "ok"
    with pytest.raises(ValidationError):
        ApproveAdjustmentRequest.model_validate({"note": "x" * 301})


@pytest.mark.parametrize("payload", [{}, {"note": ""}, {"note": "  ab "}, {"note": "x" * 301}])
def test_reject_request_requires_valid_note(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RejectAdjustmentRequest.model_validate(payload)


def test_reject_request_trims_note() -> None:
    assert RejectAdjustmentRequest.model_validate({"note": "  abc  "}).note == "abc"

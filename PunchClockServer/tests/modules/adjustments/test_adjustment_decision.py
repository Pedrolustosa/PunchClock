from uuid import uuid4

import pytest

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotPendingError,
    InvalidAdjustmentError,
)
from tests.modules.adjustments.decision_helpers import add_exit
from tests.modules.adjustments.helpers import NOW

ADMIN_ID = uuid4()


def test_approve_records_decision() -> None:
    approved = add_exit().approve(ADMIN_ID, NOW, "  Conferido com o gestor  ")

    assert approved.status == AdjustmentStatus.APPROVED
    assert approved.decided_by == ADMIN_ID
    assert approved.decided_at == NOW
    assert approved.updated_at == NOW
    assert approved.decision_note == "Conferido com o gestor"


@pytest.mark.parametrize("note", [None, "", "   "])
def test_approve_turns_empty_note_into_none(note: str | None) -> None:
    assert add_exit().approve(ADMIN_ID, NOW, note).decision_note is None


def test_approve_rejects_note_too_long() -> None:
    with pytest.raises(InvalidAdjustmentError):
        add_exit().approve(ADMIN_ID, NOW, "x" * 301)


def test_reject_records_trimmed_note() -> None:
    rejected = add_exit().reject(ADMIN_ID, NOW, "  Sem evidência  ")

    assert rejected.status == AdjustmentStatus.REJECTED
    assert rejected.decided_by == ADMIN_ID
    assert rejected.decided_at == NOW
    assert rejected.decision_note == "Sem evidência"


@pytest.mark.parametrize("note", [None, "", "   ", "ab", "  ab  ", "x" * 301])
def test_reject_requires_note_between_3_and_300(note: str | None) -> None:
    with pytest.raises(InvalidAdjustmentError):
        add_exit().reject(ADMIN_ID, NOW, note)


@pytest.mark.parametrize(
    "status",
    [AdjustmentStatus.APPROVED, AdjustmentStatus.REJECTED, AdjustmentStatus.CANCELLED],
)
def test_decisions_only_from_pending(status: AdjustmentStatus) -> None:
    request = add_exit(status=status)

    with pytest.raises(AdjustmentNotPendingError):
        request.approve(ADMIN_ID, NOW, None)
    with pytest.raises(AdjustmentNotPendingError):
        request.reject(ADMIN_ID, NOW, "Motivo válido")

import pytest

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotPendingError,
    InvalidAdjustmentError,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.modules.adjustments.helpers import NOW, at, make_request


def test_cancel_pending_changes_status_and_updated_at() -> None:
    request = make_request(AdjustmentKind.ADD, punch_type=PunchType.EXIT, requested_at=at(17))
    later = NOW.replace(hour=19)

    cancelled = request.cancel(later)

    assert cancelled.status == AdjustmentStatus.CANCELLED
    assert cancelled.updated_at == later
    assert cancelled.created_at == request.created_at
    assert request.status == AdjustmentStatus.PENDING


def test_cancel_rejects_not_pending() -> None:
    request = make_request(
        AdjustmentKind.ADD,
        punch_type=PunchType.EXIT,
        requested_at=at(17),
        status=AdjustmentStatus.CANCELLED,
    )

    with pytest.raises(AdjustmentNotPendingError):
        request.cancel(NOW)


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": AdjustmentKind.ADD, "requested_at": at(17)},
        {"kind": AdjustmentKind.ADD, "punch_type": PunchType.EXIT},
        {"kind": AdjustmentKind.CHANGE, "punch_type": PunchType.EXIT, "requested_at": at(17)},
        {"kind": AdjustmentKind.REMOVE, "punch_type": PunchType.EXIT},
    ],
)
def test_rejects_fields_by_kind(fields: dict[str, object]) -> None:
    with pytest.raises(InvalidAdjustmentError):
        make_request(**fields)


@pytest.mark.parametrize("reason", ["abcd", "x" * 301, " padded "])
def test_rejects_invalid_reason(reason: str) -> None:
    with pytest.raises(InvalidAdjustmentError):
        make_request(
            AdjustmentKind.ADD, punch_type=PunchType.EXIT, requested_at=at(17), reason=reason
        )

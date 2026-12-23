from datetime import UTC, date, datetime, time
from uuid import UUID, uuid4

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.punch_snapshot import PunchSnapshot
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.modules.timesheets.helpers import RECIFE

DAY = date(2026, 12, 10)
NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=RECIFE).astimezone(UTC)


def snapshot(punch_type: PunchType, hour: int, minute: int = 0) -> PunchSnapshot:
    return PunchSnapshot(punch_type, at(hour, minute), uuid4())


def full_day() -> list[PunchSnapshot]:
    return [
        snapshot(PunchType.ENTRY, 8),
        snapshot(PunchType.LUNCH_START, 12),
        snapshot(PunchType.LUNCH_END, 13),
        snapshot(PunchType.EXIT, 17),
    ]


def make_request(
    kind: AdjustmentKind,
    punch_type: PunchType | None = None,
    punch_id: UUID | None = None,
    requested_at: datetime | None = None,
    user_id: UUID | None = None,
    work_date: date = DAY,
    status: AdjustmentStatus = AdjustmentStatus.PENDING,
    created_at: datetime = NOW,
    reason: str = "Esqueci de bater",
) -> AdjustmentRequest:
    return AdjustmentRequest(
        id=uuid4(),
        user_id=user_id or uuid4(),
        work_date=work_date,
        kind=kind,
        punch_type=punch_type,
        punch_id=punch_id,
        requested_at=requested_at,
        reason=reason,
        status=status,
        created_at=created_at,
        updated_at=created_at,
    )


def add(punch_type: PunchType, hour: int, minute: int = 0) -> AdjustmentRequest:
    return make_request(AdjustmentKind.ADD, punch_type=punch_type, requested_at=at(hour, minute))


def change(target: PunchSnapshot, hour: int, minute: int = 0) -> AdjustmentRequest:
    return make_request(
        AdjustmentKind.CHANGE,
        punch_type=target.type,
        punch_id=target.punch_id,
        requested_at=at(hour, minute),
    )


def remove(target: PunchSnapshot) -> AdjustmentRequest:
    return make_request(AdjustmentKind.REMOVE, punch_type=target.type, punch_id=target.punch_id)

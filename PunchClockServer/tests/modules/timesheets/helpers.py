from datetime import UTC, date, datetime, time
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType

RECIFE = ZoneInfo("America/Recife")
TODAY = date(2026, 12, 23)
NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)


def local_punch(
    user_id: UUID, day: date, punch_type: PunchType, hour: int, minute: int = 0
) -> Punch:
    punched_at = datetime.combine(day, time(hour, minute), tzinfo=RECIFE).astimezone(UTC)
    return Punch(
        id=uuid4(),
        user_id=user_id,
        type=punch_type,
        punched_at=punched_at,
        work_date=day,
    )


def full_day(user_id: UUID, day: date) -> list[Punch]:
    return [
        local_punch(user_id, day, PunchType.ENTRY, 8),
        local_punch(user_id, day, PunchType.LUNCH_START, 12),
        local_punch(user_id, day, PunchType.LUNCH_END, 13),
        local_punch(user_id, day, PunchType.EXIT, 17, 30),
    ]

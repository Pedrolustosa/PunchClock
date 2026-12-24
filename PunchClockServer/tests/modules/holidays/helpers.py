from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind

NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
ADMIN_ID = uuid4()


def make_holiday(
    day: date,
    name: str = "Feriado",
    kind: HolidayKind = HolidayKind.NATIONAL,
    created_by: UUID = ADMIN_ID,
) -> Holiday:
    return Holiday(
        id=uuid4(),
        date=day,
        name=name,
        kind=kind,
        created_by=created_by,
        created_at=NOW,
    )

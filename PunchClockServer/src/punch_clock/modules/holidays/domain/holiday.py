from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.holidays.domain.exceptions import InvalidHolidayError
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind

MIN_NAME_LENGTH = 3
MAX_NAME_LENGTH = 80
MIN_YEAR = 2000
MAX_YEAR = 2100
EARLIEST_DATE = date(MIN_YEAR, 1, 1)
LATEST_DATE = date(MAX_YEAR, 12, 31)


@dataclass(frozen=True, slots=True)
class Holiday:
    id: UUID
    date: date
    name: str
    kind: HolidayKind
    created_by: UUID
    created_at: datetime

    def __post_init__(self) -> None:
        if not EARLIEST_DATE <= self.date <= LATEST_DATE:
            raise InvalidHolidayError(
                f"The date must be between {EARLIEST_DATE.isoformat()} "
                f"and {LATEST_DATE.isoformat()}.",
                field="date",
            )
        if (
            self.name != self.name.strip()
            or not MIN_NAME_LENGTH <= len(self.name) <= MAX_NAME_LENGTH
        ):
            raise InvalidHolidayError(
                f"The name must have between {MIN_NAME_LENGTH} and {MAX_NAME_LENGTH} characters.",
                field="name",
            )

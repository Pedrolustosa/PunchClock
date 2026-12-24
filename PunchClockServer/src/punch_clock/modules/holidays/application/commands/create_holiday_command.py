from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind


@dataclass(frozen=True, slots=True)
class CreateHolidayCommand:
    day: date
    name: str
    kind: HolidayKind
    actor_id: UUID

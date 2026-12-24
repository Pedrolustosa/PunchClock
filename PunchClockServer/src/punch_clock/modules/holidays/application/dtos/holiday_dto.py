import datetime
from uuid import UUID

from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.shared.schemas import CamelModel


class HolidayDto(CamelModel):
    id: UUID
    date: datetime.date
    weekday: Weekday
    name: str
    kind: HolidayKind

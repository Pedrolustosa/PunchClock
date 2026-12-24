from punch_clock.modules.holidays.application.dtos.holiday_dto import HolidayDto
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.schedules.application.work_schedule import Weekday


def to_holiday_dto(holiday: Holiday) -> HolidayDto:
    return HolidayDto(
        id=holiday.id,
        date=holiday.date,
        weekday=Weekday.from_date(holiday.date),
        name=holiday.name,
        kind=holiday.kind,
    )

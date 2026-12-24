from datetime import date
from zoneinfo import ZoneInfo

from punch_clock.modules.holidays.application.mappers import to_holiday_dto
from punch_clock.modules.holidays.application.ports.holiday_repository import (
    HolidayRepository,
)
from punch_clock.modules.holidays.application.queries.list_holidays_query import (
    ListHolidaysQuery,
)
from punch_clock.modules.holidays.application.responses.holidays_response import (
    HolidaysResponse,
)
from punch_clock.shared.clock import Clock


class ListHolidaysHandler:
    def __init__(self, holidays: HolidayRepository, clock: Clock, time_zone: ZoneInfo) -> None:
        self._holidays = holidays
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: ListHolidaysQuery) -> HolidaysResponse:
        year = query.year or self._clock.now().astimezone(self._time_zone).year
        holidays = await self._holidays.list_between(date(year, 1, 1), date(year, 12, 31))
        return HolidaysResponse(year=year, items=[to_holiday_dto(holiday) for holiday in holidays])

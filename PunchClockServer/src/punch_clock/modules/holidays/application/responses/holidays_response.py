from punch_clock.modules.holidays.application.dtos.holiday_dto import HolidayDto
from punch_clock.shared.schemas import CamelModel


class HolidaysResponse(CamelModel):
    year: int
    items: list[HolidayDto]

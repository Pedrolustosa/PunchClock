from punch_clock.modules.holidays.application.dtos.holiday_dto import HolidayDto
from punch_clock.shared.schemas import CamelModel


class ImportResultDto(CamelModel):
    created: int
    skipped: int
    items: list[HolidayDto]

from pydantic import Field

from punch_clock.modules.holidays.domain.holiday import MAX_YEAR, MIN_YEAR
from punch_clock.shared.schemas import CamelModel


class ListHolidaysParams(CamelModel):
    year: int | None = Field(default=None, ge=MIN_YEAR, le=MAX_YEAR)

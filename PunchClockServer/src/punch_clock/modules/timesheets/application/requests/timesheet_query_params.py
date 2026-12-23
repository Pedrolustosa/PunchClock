from pydantic import Field

from punch_clock.shared.schemas import CamelModel

MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


class TimesheetQueryParams(CamelModel):
    month: str | None = Field(default=None, pattern=MONTH_PATTERN)

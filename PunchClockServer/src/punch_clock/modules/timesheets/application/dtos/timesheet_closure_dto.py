from datetime import datetime

from punch_clock.shared.schemas import CamelModel


class TimesheetClosureDto(CamelModel):
    closed_at: datetime
    closed_by_name: str

from datetime import date, datetime

from punch_clock.modules.punches.application.dtos.day_summary_dto import DaySummaryDto
from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.schemas import CamelModel


class TodayPunchesResponse(CamelModel):
    work_date: date
    server_time: datetime
    punches: list[PunchDto]
    allowed_types: list[PunchType]
    summary: DaySummaryDto

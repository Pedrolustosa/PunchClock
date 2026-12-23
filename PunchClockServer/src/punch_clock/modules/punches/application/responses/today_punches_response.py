from datetime import date

from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.schemas import CamelModel


class TodayPunchesResponse(CamelModel):
    work_date: date
    punches: list[PunchDto]
    allowed_types: list[PunchType]

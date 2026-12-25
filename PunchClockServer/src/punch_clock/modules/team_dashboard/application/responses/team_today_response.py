import datetime

from punch_clock.modules.team_dashboard.application.dtos.today_counts_dto import TodayCountsDto
from punch_clock.modules.team_dashboard.application.dtos.today_employee_dto import TodayEmployeeDto
from punch_clock.shared.schemas import CamelModel


class TeamTodayResponse(CamelModel):
    date: datetime.date
    server_time: datetime.datetime
    counts: TodayCountsDto
    items: list[TodayEmployeeDto]

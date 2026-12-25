from punch_clock.modules.team_dashboard.application.dtos.month_to_date_dto import MonthToDateDto
from punch_clock.modules.team_dashboard.application.dtos.trend_day_dto import TrendDayDto
from punch_clock.shared.schemas import CamelModel


class TeamSummaryResponse(CamelModel):
    month: str
    month_to_date: MonthToDateDto
    pending_adjustments: int
    incomplete_days_last7: int
    trend: list[TrendDayDto]

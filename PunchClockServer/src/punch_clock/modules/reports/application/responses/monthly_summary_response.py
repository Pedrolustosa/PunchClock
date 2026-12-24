from punch_clock.modules.reports.application.dtos.monthly_summary_row_dto import (
    MonthlySummaryRowDto,
)
from punch_clock.modules.reports.application.dtos.monthly_summary_totals_dto import (
    MonthlySummaryTotalsDto,
)
from punch_clock.shared.schemas import CamelModel


class MonthlySummaryResponse(CamelModel):
    month: str
    is_closed: bool
    items: list[MonthlySummaryRowDto]
    totals: MonthlySummaryTotalsDto

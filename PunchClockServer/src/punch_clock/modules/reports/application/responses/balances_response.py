from punch_clock.modules.reports.application.dtos.balance_row_dto import BalanceRowDto
from punch_clock.modules.reports.application.dtos.balance_totals_dto import BalanceTotalsDto
from punch_clock.shared.schemas import CamelModel


class BalancesResponse(CamelModel):
    items: list[BalanceRowDto]
    totals: BalanceTotalsDto

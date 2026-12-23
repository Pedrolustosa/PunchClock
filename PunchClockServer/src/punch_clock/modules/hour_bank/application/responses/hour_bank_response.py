from uuid import UUID

from punch_clock.modules.hour_bank.application.dtos.hour_bank_entry_dto import HourBankEntryDto
from punch_clock.modules.hour_bank.application.dtos.month_balance_dto import MonthBalanceDto
from punch_clock.shared.schemas import CamelModel


class HourBankResponse(CamelModel):
    user_id: UUID
    full_name: str
    time_zone: str
    since: str | None
    balance_seconds: int
    calculated_seconds: int
    adjustments_seconds: int
    months: list[MonthBalanceDto]
    entries: list[HourBankEntryDto]

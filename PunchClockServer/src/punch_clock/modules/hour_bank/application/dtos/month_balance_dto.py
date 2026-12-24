from punch_clock.shared.schemas import CamelModel


class MonthBalanceDto(CamelModel):
    month: str
    calculated_seconds: int
    adjustments_seconds: int
    balance_seconds: int
    cumulative_seconds: int
    is_closed: bool = False

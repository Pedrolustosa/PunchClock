from punch_clock.shared.schemas import CamelModel


class BalanceTotalsDto(CamelModel):
    employee_count: int
    positive_seconds: int
    negative_seconds: int
    net_seconds: int

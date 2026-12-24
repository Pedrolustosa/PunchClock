from punch_clock.shared.schemas import CamelModel


class ClosureTotalsDto(CamelModel):
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int

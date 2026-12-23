from punch_clock.shared.schemas import CamelModel


class TimesheetTotalsDto(CamelModel):
    worked_seconds: int
    days_with_records: int
    incomplete_days: int

from punch_clock.shared.schemas import CamelModel


class TimesheetTotalsDto(CamelModel):
    worked_seconds: int
    days_with_records: int
    incomplete_days: int
    expected_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    counted_days: int
    absence_days: int = 0
    unjustified_absence_days: int = 0
    holiday_days: int = 0

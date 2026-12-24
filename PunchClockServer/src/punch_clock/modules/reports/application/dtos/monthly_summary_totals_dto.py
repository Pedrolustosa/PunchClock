from punch_clock.shared.schemas import CamelModel


class MonthlySummaryTotalsDto(CamelModel):
    employee_count: int
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    unjustified_absence_days: int
    incomplete_days: int
    days_with_records: int

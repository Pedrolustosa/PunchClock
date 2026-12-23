from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DayCalculation:
    counts_for_balance: bool
    expected_seconds: int
    balance_seconds: int
    late_seconds: int
    early_leave_seconds: int
    is_unjustified_absence: bool = False

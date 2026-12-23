from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BalanceTotals:
    expected_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    counted_days: int

from dataclasses import dataclass
from datetime import date, time
from uuid import UUID

from punch_clock.modules.schedules.application.work_schedule import Weekday


@dataclass(frozen=True, slots=True)
class SnapshotScheduleChange:
    effective_from: date
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: frozenset[Weekday]


@dataclass(frozen=True, slots=True)
class MonthSnapshot:
    id: UUID
    closure_id: UUID
    user_id: UUID
    expected_seconds: int
    worked_seconds: int
    balance_seconds: int
    overtime_seconds: int
    deficit_seconds: int
    late_seconds: int
    early_leave_seconds: int
    counted_days: int
    days_with_records: int
    incomplete_days: int
    absence_days: int
    unjustified_absence_days: int
    holiday_days: int
    start_time: time
    end_time: time
    lunch_minutes: int
    tolerance_minutes: int
    work_days: frozenset[Weekday]
    schedule_changes: tuple[SnapshotScheduleChange, ...] = ()

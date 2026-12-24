from datetime import time

from punch_clock.modules.closures.application.dtos.snapshot_user_dto import SnapshotUserDto
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.shared.schemas import CamelModel


class EmployeeSnapshotDto(CamelModel):
    user: SnapshotUserDto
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
    work_days: list[Weekday]

from collections.abc import Collection, Mapping

from punch_clock.modules.closures.application.dtos.closure_dto import ClosureDto
from punch_clock.modules.closures.application.dtos.employee_snapshot_dto import (
    EmployeeSnapshotDto,
)
from punch_clock.modules.closures.application.dtos.snapshot_user_dto import SnapshotUserDto
from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.month_snapshot import MonthSnapshot
from punch_clock.modules.schedules.application.work_schedule import Weekday
from punch_clock.modules.users.domain.user import User

UNKNOWN_NAME = "—"


def ordered_work_days(work_days: Collection[Weekday]) -> list[Weekday]:
    return [day for day in Weekday if day in work_days]


def to_employee_snapshot_dto(user: User, snapshot: MonthSnapshot) -> EmployeeSnapshotDto:
    return EmployeeSnapshotDto(
        user=SnapshotUserDto(id=user.id, full_name=user.full_name, email=user.email),
        expected_seconds=snapshot.expected_seconds,
        worked_seconds=snapshot.worked_seconds,
        balance_seconds=snapshot.balance_seconds,
        overtime_seconds=snapshot.overtime_seconds,
        deficit_seconds=snapshot.deficit_seconds,
        late_seconds=snapshot.late_seconds,
        early_leave_seconds=snapshot.early_leave_seconds,
        counted_days=snapshot.counted_days,
        days_with_records=snapshot.days_with_records,
        incomplete_days=snapshot.incomplete_days,
        absence_days=snapshot.absence_days,
        unjustified_absence_days=snapshot.unjustified_absence_days,
        holiday_days=snapshot.holiday_days,
        start_time=snapshot.start_time,
        end_time=snapshot.end_time,
        lunch_minutes=snapshot.lunch_minutes,
        tolerance_minutes=snapshot.tolerance_minutes,
        work_days=ordered_work_days(snapshot.work_days),
    )


def to_closure_dto(
    closure: MonthClosure, names: Mapping[object, str], employee_count: int
) -> ClosureDto:
    return ClosureDto(
        month=closure.month,
        closed_at=closure.closed_at,
        closed_by=closure.closed_by,
        closed_by_name=names.get(closure.closed_by, UNKNOWN_NAME),
        employee_count=employee_count,
    )

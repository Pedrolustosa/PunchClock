from dataclasses import dataclass
from uuid import UUID, uuid4

from punch_clock.modules.closures.application.ports.month_summary_provider import (
    MonthSummaryProvider,
)
from punch_clock.modules.closures.domain.month_key import month_bounds
from punch_clock.modules.closures.domain.month_snapshot import (
    MonthSnapshot,
    SnapshotScheduleChange,
)
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.month_summary import MonthSummary
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User


@dataclass(frozen=True, slots=True)
class EmployeeSnapshot:
    user: User
    snapshot: MonthSnapshot


def to_snapshot(closure_id: UUID, user_id: UUID, summary: MonthSummary) -> MonthSnapshot:
    totals = summary.totals
    schedule = summary.schedule
    return MonthSnapshot(
        id=uuid4(),
        closure_id=closure_id,
        user_id=user_id,
        expected_seconds=totals.expected_seconds,
        worked_seconds=totals.worked_seconds,
        balance_seconds=totals.balance_seconds,
        overtime_seconds=totals.overtime_seconds,
        deficit_seconds=totals.deficit_seconds,
        late_seconds=totals.late_seconds,
        early_leave_seconds=totals.early_leave_seconds,
        counted_days=totals.counted_days,
        days_with_records=totals.days_with_records,
        incomplete_days=totals.incomplete_days,
        absence_days=totals.absence_days,
        unjustified_absence_days=totals.unjustified_absence_days,
        holiday_days=totals.holiday_days,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        lunch_minutes=schedule.lunch_minutes,
        tolerance_minutes=schedule.tolerance_minutes,
        work_days=frozenset(schedule.work_days),
        schedule_changes=tuple(
            SnapshotScheduleChange(
                effective_from=change.effective_from,
                start_time=change.start_time,
                end_time=change.end_time,
                lunch_minutes=change.lunch_minutes,
                tolerance_minutes=change.tolerance_minutes,
                work_days=frozenset(change.work_days),
            )
            for change in summary.schedule_changes
        ),
    )


class SnapshotBuilder:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        summaries: MonthSummaryProvider,
    ) -> None:
        self._users = users
        self._punches = punches
        self._summaries = summaries

    async def build(self, month: str, closure_id: UUID) -> list[EmployeeSnapshot]:
        first_day, last_day = month_bounds(month)
        period = MonthPeriod.containing(first_day)
        first_work_dates = await self._punches.get_first_work_dates()
        eligible = sorted(
            (
                user
                for user in await self._users.list_all()
                if user.id in first_work_dates and first_work_dates[user.id] <= last_day
            ),
            key=lambda user: (user.full_name.casefold(), str(user.id)),
        )
        result: list[EmployeeSnapshot] = []
        for user in eligible:
            summary = await self._summaries.month_summary(user.id, period)
            result.append(EmployeeSnapshot(user, to_snapshot(closure_id, user.id, summary)))
        return result

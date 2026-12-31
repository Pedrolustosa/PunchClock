from collections.abc import Collection
from datetime import UTC, date, datetime, time
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.closures.application.handlers.close_month_handler import (
    CloseMonthHandler,
)
from punch_clock.modules.closures.application.handlers.get_closure_handler import (
    GetClosureHandler,
)
from punch_clock.modules.closures.application.handlers.list_closures_handler import (
    ListClosuresHandler,
)
from punch_clock.modules.closures.application.handlers.preview_closure_handler import (
    PreviewClosureHandler,
)
from punch_clock.modules.closures.application.handlers.reopen_month_handler import (
    ReopenMonthHandler,
)
from punch_clock.modules.closures.application.ports.month_summary_provider import (
    MonthSummaryProvider,
)
from punch_clock.modules.closures.application.snapshot_builder import SnapshotBuilder
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosureInfo,
    ScheduleSnapshot,
    ScheduleSnapshotChange,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryAdjustmentRepository,
    InMemoryClosureRepository,
    InMemoryHolidayRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.timesheets.helpers import RECIFE, full_day, local_punch

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
WEEKDAYS = frozenset(
    {Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY}
)

ADMIN = make_user(email="admin@punchclock.dev", full_name="Administrator", roles=(UserRole.ADMIN,))
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BRUNO = make_user(email="bruno@punchclock.dev", full_name="Bruno Lima")
CAIO = make_user(email="caio@punchclock.dev", full_name="Caio Reis")
DORA = make_user(email="dora@punchclock.dev", full_name="Dora Melo", is_active=False)


def ana_november() -> list[Punch]:
    return full_day(ANA.id, date(2026, 11, 2)) + [
        local_punch(ANA.id, date(2026, 11, 3), PunchType.ENTRY, 8, 20),
        local_punch(ANA.id, date(2026, 11, 3), PunchType.LUNCH_START, 12),
        local_punch(ANA.id, date(2026, 11, 3), PunchType.LUNCH_END, 13),
        local_punch(ANA.id, date(2026, 11, 3), PunchType.EXIT, 16, 30),
        local_punch(ANA.id, date(2026, 11, 4), PunchType.ENTRY, 8),
    ]


def make_schedule(
    user_id: UUID,
    start: time = time(9, 0),
    end: time = time(18, 0),
    lunch: int = 60,
    tolerance: int = 0,
    work_days: frozenset[Weekday] = WEEKDAYS,
) -> WorkSchedule:
    return WorkSchedule(
        user_id=user_id,
        start_time=start,
        end_time=end,
        lunch_minutes=lunch,
        tolerance_minutes=tolerance,
        work_days=work_days,
        updated_at=NOW,
    )


class InMemoryClosedMonthReader:
    def __init__(self, closures: InMemoryClosureRepository, users: InMemoryUserRepository) -> None:
        self._closures = closures
        self._users = users

    async def get_closure(self, month: str) -> ClosureInfo | None:
        closure = await self._closures.get_by_month(month)
        if closure is None:
            return None
        admin = await self._users.get_by_id(closure.closed_by)
        return ClosureInfo(
            closed_at=closure.closed_at, closed_by_name=admin.full_name if admin else ""
        )

    async def get_schedule_snapshots(
        self, user_ids: Collection[UUID], months: Collection[str]
    ) -> dict[tuple[UUID, str], ScheduleSnapshot]:
        snapshots: dict[tuple[UUID, str], ScheduleSnapshot] = {}
        for month in months:
            closure = await self._closures.get_by_month(month)
            if closure is None:
                continue
            for snapshot in await self._closures.list_snapshots(closure.id):
                if snapshot.user_id in user_ids:
                    snapshots[(snapshot.user_id, month)] = ScheduleSnapshot(
                        start_time=snapshot.start_time,
                        end_time=snapshot.end_time,
                        lunch_minutes=snapshot.lunch_minutes,
                        tolerance_minutes=snapshot.tolerance_minutes,
                        work_days=snapshot.work_days,
                        changes=tuple(
                            ScheduleSnapshotChange(
                                effective_from=change.effective_from,
                                start_time=change.start_time,
                                end_time=change.end_time,
                                lunch_minutes=change.lunch_minutes,
                                tolerance_minutes=change.tolerance_minutes,
                                work_days=change.work_days,
                            )
                            for change in snapshot.schedule_changes
                        ),
                    )
        return snapshots


class ClosureScenario:
    def __init__(
        self,
        users: list[User] | None = None,
        punches: list[Punch] | None = None,
        schedules: list[WorkSchedule] | None = None,
        requests: list[AdjustmentRequest] | None = None,
        now: datetime = NOW,
    ) -> None:
        self.users = InMemoryUserRepository(users if users is not None else [ADMIN, ANA])
        self.punches = InMemoryPunchRepository(punches)
        self.schedules = InMemoryScheduleRepository(schedules)
        self.adjustments = InMemoryAdjustmentRepository(requests, self.users)
        self.closures = InMemoryClosureRepository()
        self.unit_of_work = FakeUnitOfWork(self.closures)
        self.audit = FakeAuditLogger()
        self.notifications = FakeNotificationPublisher()
        self.clock = FixedClock(now)
        self.reader = InMemoryClosedMonthReader(self.closures, self.users)
        self.summaries: MonthSummaryProvider = self.timesheets()

    def timesheets(self, with_closures: bool = False) -> TimesheetService:
        return TimesheetService(
            self.users,
            self.schedules,
            self.punches,
            self.clock,
            RECIFE,
            InMemoryAbsenceRepository(),
            InMemoryHolidayRepository(),
            self.reader if with_closures else None,
        )

    def builder(self) -> SnapshotBuilder:
        return SnapshotBuilder(self.users, self.punches, self.summaries)

    def close_handler(self) -> CloseMonthHandler:
        return CloseMonthHandler(
            self.closures,
            self.adjustments,
            self.users,
            self.builder(),
            self.clock,
            RECIFE,
            self.unit_of_work,
            self.audit,
            self.notifications,
        )

    def preview_handler(self) -> PreviewClosureHandler:
        return PreviewClosureHandler(
            self.closures, self.adjustments, self.builder(), self.clock, RECIFE
        )

    def reopen_handler(self) -> ReopenMonthHandler:
        return ReopenMonthHandler(self.closures, self.unit_of_work, self.audit)

    def get_handler(self) -> GetClosureHandler:
        return GetClosureHandler(self.closures, self.users)

    def list_handler(self) -> ListClosuresHandler:
        return ListClosuresHandler(self.closures, self.users)

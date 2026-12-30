from dataclasses import replace
from datetime import UTC, date, datetime, time
from typing import Any

from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.reports.application.handlers.monthly_summary_handler import (
    MonthlySummaryHandler,
)
from punch_clock.modules.reports.application.handlers.occurrences_handler import (
    OccurrencesHandler,
)
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.team_dashboard.application.handlers.get_team_summary_handler import (
    GetTeamSummaryHandler,
)
from punch_clock.modules.team_dashboard.application.handlers.get_team_today_handler import (
    GetTeamTodayHandler,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeTeamAccess,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryAdjustmentRepository,
    InMemoryHolidayRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.reports.helpers import FakeClosedMonths
from tests.modules.timesheets.helpers import RECIFE

TODAY = date(2026, 12, 17)


def local_now(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=RECIFE).astimezone(UTC)


def person(name: str, department: str | None = None, **changes: Any) -> User:
    email = f"{name.split()[0].lower()}@empresa.dev"
    return replace(make_user(email=email, full_name=name), department=department, **changes)


def manager(name: str, department: str | None = None) -> User:
    return replace(
        make_user(
            email=f"{name.split()[0].lower()}@empresa.dev",
            full_name=name,
            roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
        ),
        department=department,
    )


class CallCounter:
    def __init__(self, target: Any, calls: list[str]) -> None:
        self._target = target
        self._calls = calls

    def __getattr__(self, name: str) -> Any:
        attribute = getattr(self._target, name)
        if not callable(attribute):
            return attribute

        async def counted(*args: Any, **kwargs: Any) -> Any:
            self._calls.append(name)
            return await attribute(*args, **kwargs)

        return counted


class DashboardScenario:
    def __init__(
        self,
        users: list[User],
        now: datetime,
        punches: list[Punch] | None = None,
        schedules: list[WorkSchedule] | None = None,
        absences: list[Absence] | None = None,
        holidays: list[Holiday] | None = None,
        adjustments: list[AdjustmentRequest] | None = None,
    ) -> None:
        self.users = InMemoryUserRepository(users)
        self.punches = InMemoryPunchRepository(punches or [])
        self.schedules = InMemoryScheduleRepository(schedules or [])
        self.absences = InMemoryAbsenceRepository(absences or [])
        self.holidays = InMemoryHolidayRepository(holidays or [])
        self.adjustments = InMemoryAdjustmentRepository(adjustments or [])
        self.clock = FixedClock(now)
        self.closed_months = FakeClosedMonths()
        self.calls: list[str] = []

    def team(self) -> FakeTeamAccess:
        return FakeTeamAccess(self.users)

    def timesheets(self) -> TimesheetService:
        return TimesheetService(
            self.users,
            self.schedules,
            self.punches,
            self.clock,
            RECIFE,
            self.absences,
            self.holidays,
            self.closed_months,
        )

    def today(self, counted: bool = False) -> GetTeamTodayHandler:
        def wrap(target: Any) -> Any:
            return CallCounter(target, self.calls) if counted else target

        return GetTeamTodayHandler(
            wrap(self.users),
            wrap(self.punches),
            wrap(self.schedules),
            wrap(self.absences),
            wrap(self.holidays),
            self.clock,
            RECIFE,
            wrap(self.team()),
        )

    def summary(self) -> GetTeamSummaryHandler:
        return GetTeamSummaryHandler(
            self.users,
            self.punches,
            self.timesheets(),
            self.adjustments,
            self.clock,
            RECIFE,
            self.team(),
        )

    def monthly(self) -> MonthlySummaryHandler:
        return MonthlySummaryHandler(
            self.users,
            self.punches,
            self.timesheets(),
            self.closed_months,
            self.clock,
            RECIFE,
            self.team(),
        )

    def occurrences(self) -> OccurrencesHandler:
        return OccurrencesHandler(
            self.users, self.punches, self.timesheets(), self.clock, RECIFE, self.team()
        )

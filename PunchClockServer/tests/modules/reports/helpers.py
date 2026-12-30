from collections.abc import Collection
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from punch_clock.modules.hour_bank.application.hour_bank_calculator import HourBankCalculator
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.application.handlers.balances_handler import BalancesHandler
from punch_clock.modules.reports.application.handlers.monthly_summary_handler import (
    MonthlySummaryHandler,
)
from punch_clock.modules.reports.application.handlers.occurrences_handler import (
    OccurrencesHandler,
)
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosureInfo,
    ScheduleSnapshot,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeTeamAccess,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
    InMemoryHourBankEntryRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.timesheets.helpers import RECIFE, full_day, local_punch

NOW = datetime(2026, 12, 24, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 24)


def employee(name: str, email: str, department: str | None, registration: str, **changes) -> User:
    return replace(
        make_user(email=email, full_name=name),
        department=department,
        registration_number=registration,
        **changes,
    )


ADMIN = replace(
    make_user(email="admin@punchclock.dev", full_name="Administrator", roles=(UserRole.ADMIN,)),
    department=" ",
)
ANA = employee("Ana Souza", "ana@empresa.dev", "TI", "A-1")
BRUNO = employee("Bruno Lima", "bruno_50%@empresa.dev", "RH", "B-2")
CAIO = employee("Caio Reis", "caio@empresa.dev", "ti", "C-3", is_active=False)
DORA = employee("Dora Melo", "dora@empresa.dev", "Financeiro", "D-4")
EVA = employee("Eva Nunes", "eva@empresa.dev", "RH", "E-5")


def weekdays(first: date, last: date) -> list[date]:
    days = []
    current = first
    while current <= last:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return days


def november_punches() -> list[Punch]:
    punches: list[Punch] = []
    for day in weekdays(date(2026, 11, 2), date(2026, 11, 30)):
        if day != date(2026, 11, 10):
            punches += full_day(ANA.id, day)
    punches += [
        local_punch(BRUNO.id, date(2026, 11, 3), PunchType.ENTRY, 8, 40),
        local_punch(BRUNO.id, date(2026, 11, 3), PunchType.LUNCH_START, 12),
        local_punch(BRUNO.id, date(2026, 11, 3), PunchType.LUNCH_END, 13),
        local_punch(BRUNO.id, date(2026, 11, 3), PunchType.EXIT, 16, 0),
        local_punch(BRUNO.id, date(2026, 11, 4), PunchType.ENTRY, 8, 0),
    ]
    punches += full_day(CAIO.id, date(2026, 11, 16))
    punches += full_day(EVA.id, date(2026, 12, 7))
    return punches


class FakeClosedMonths:
    def __init__(self, *months: str) -> None:
        self.months = set(months)

    async def get_closure(self, month: str) -> ClosureInfo | None:
        if month not in self.months:
            return None
        return ClosureInfo(closed_at=NOW, closed_by_name=ADMIN.full_name)

    async def get_schedule_snapshots(
        self, user_ids: Collection[UUID], months: Collection[str]
    ) -> dict[tuple[UUID, str], ScheduleSnapshot]:
        return {}


class ReportScenario:
    def __init__(
        self,
        users: list[User] | None = None,
        punches: list[Punch] | None = None,
        closed: tuple[str, ...] = (),
    ) -> None:
        self.users = InMemoryUserRepository(
            users if users is not None else [ADMIN, ANA, BRUNO, CAIO, DORA, EVA]
        )
        self.punches = InMemoryPunchRepository(
            punches if punches is not None else november_punches()
        )
        self.schedules = InMemoryScheduleRepository()
        self.entries = InMemoryHourBankEntryRepository()
        self.clock = FixedClock(NOW)
        self.closed_months = FakeClosedMonths(*closed)

    def timesheets(self) -> TimesheetService:
        return TimesheetService(
            self.users,
            self.schedules,
            self.punches,
            self.clock,
            RECIFE,
            InMemoryAbsenceRepository(),
            InMemoryHolidayRepository(),
            self.closed_months,
        )

    def team(self) -> FakeTeamAccess:
        return FakeTeamAccess(self.users)

    def calculator(self) -> HourBankCalculator:
        return HourBankCalculator(self.entries, self.timesheets(), self.clock, RECIFE)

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

    def balances(self) -> BalancesHandler:
        return BalancesHandler(self.users, self.punches, self.calculator(), self.team())

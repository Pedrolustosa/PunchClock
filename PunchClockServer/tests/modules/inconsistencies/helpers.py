from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time
from uuid import UUID, uuid4

from punch_clock.modules.inconsistencies.application.services.finding_service import (
    FindingService,
)
from punch_clock.modules.inconsistencies.domain.day_punches import DayPunches, LocalPunch
from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeFindingInputReader,
    FakeTeamAccess,
    FakeUnitOfWork,
    FixedClock,
    InMemoryDismissalRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.timesheets.helpers import RECIFE

NOW = datetime(2026, 12, 25, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 25)
YESTERDAY = date(2026, 12, 24)

FULL_DAY = ("08:00", "12:00", "13:00", "17:00")
TYPES_BY_COUNT = {
    0: (),
    1: ("Entry",),
    2: ("Entry", "Exit"),
    3: ("Entry", "LunchStart", "LunchEnd"),
    4: ("Entry", "LunchStart", "LunchEnd", "Exit"),
}


def local(day: date, value: str) -> datetime:
    parts = [int(part) for part in value.split(":")]
    hour, minute, second = (parts + [0, 0])[:3]
    return datetime.combine(day, time(hour, minute, second), tzinfo=RECIFE)


def make_day(
    user_id: UUID,
    day: date,
    times: tuple[str, ...] = FULL_DAY,
    types: tuple[str, ...] | None = None,
    is_work_day: bool = True,
    is_holiday: bool = False,
    lunch: int | None = 60,
    absence: str | None = None,
) -> DayPunches:
    kinds = types if types is not None else TYPES_BY_COUNT[len(times)]
    return DayPunches(
        user_id=user_id,
        work_date=day,
        punches=tuple(
            LocalPunch(type=kind, at=local(day, value))
            for kind, value in zip(kinds, times, strict=True)
        ),
        is_work_day=is_work_day,
        is_holiday=is_holiday,
        expected_lunch_minutes=lunch,
        absence_kind=absence,
    )


@dataclass
class World:
    admin: User
    manager: User
    ana: User
    beto: User
    davi: User
    users: InMemoryUserRepository
    team: FakeTeamAccess
    reader: FakeFindingInputReader
    dismissals: InMemoryDismissalRepository
    audit: FakeAuditLogger
    unit_of_work: FakeUnitOfWork
    service: FindingService
    clock: FixedClock


def make_world(days: list[DayPunches] | None = None, extra: list[User] | None = None) -> World:
    admin = make_user(
        email="admin@punchclock.dev", full_name="Alice Admin", roles=(UserRole.ADMIN,)
    )
    manager = make_user(
        email="gestora@punchclock.dev",
        full_name="Gestora A",
        roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
    )
    other_manager = make_user(
        email="gestor@punchclock.dev",
        full_name="Gestor B",
        roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
    )
    ana = replace(
        make_user(email="ana@punchclock.dev", full_name="Ana Lima", manager_id=manager.id),
        department="Vendas",
    )
    beto = replace(
        make_user(email="beto@punchclock.dev", full_name="Beto Reis", manager_id=other_manager.id),
        department="Suporte",
    )
    davi = replace(
        make_user(email="davi@punchclock.dev", full_name="Davi Souza"), department="Vendas"
    )
    users = InMemoryUserRepository([admin, manager, other_manager, ana, beto, davi, *(extra or [])])
    team = FakeTeamAccess(users)
    reader = FakeFindingInputReader(days)
    dismissals = InMemoryDismissalRepository()
    clock = FixedClock(NOW)
    return World(
        admin=admin,
        manager=manager,
        ana=ana,
        beto=beto,
        davi=davi,
        users=users,
        team=team,
        reader=reader,
        dismissals=dismissals,
        audit=FakeAuditLogger(),
        unit_of_work=FakeUnitOfWork(dismissals),
        service=FindingService(users, team, reader, dismissals, clock, RECIFE),
        clock=clock,
    )


def night(user_id: UUID, day: date, value: str = "23:00") -> DayPunches:
    return make_day(user_id, day, (value,))


def make_dismissal(
    user_id: UUID, day: date, code: InconsistencyCode, note: str | None = None
) -> Dismissal:
    return Dismissal(
        id=uuid4(),
        user_id=user_id,
        work_date=day,
        code=code,
        note=note,
        dismissed_by_id=uuid4(),
        dismissed_by_name="Alice Admin",
        dismissed_at=NOW,
    )

from datetime import date, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.absences.application.commands.create_absence_command import (
    CreateAbsenceCommand,
)
from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.application.handlers.create_absence_handler import (
    CreateAbsenceHandler,
)
from punch_clock.modules.absences.application.handlers.delete_absence_handler import (
    DeleteAbsenceHandler,
)
from punch_clock.modules.absences.application.handlers.list_absences_handler import (
    ListAbsencesHandler,
)
from punch_clock.modules.absences.application.handlers.list_my_absences_handler import (
    ListMyAbsencesHandler,
)
from punch_clock.modules.absences.application.queries.list_absences_query import (
    ListAbsencesQuery,
)
from punch_clock.modules.absences.application.queries.list_my_absences_query import (
    ListMyAbsencesQuery,
)
from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.absences.domain.exceptions import (
    AbsenceNotFoundError,
    AbsenceOutOfRangeError,
    AbsenceOverlapError,
)
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.absences.helpers import NOW, TODAY, make_absence
from tests.modules.timesheets.helpers import RECIFE

ADMIN = make_user(email="admin@punchclock.dev", full_name="Alice Admin", roles=(UserRole.ADMIN,))
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BRUNO = make_user(email="bruno_50%@punchclock.dev", full_name="Bruno Lima")
CAIO = make_user(email="caio@punchclock.dev", full_name="Caio Reis", is_active=False)


class Scenario:
    def __init__(self, absences: list[Absence] | None = None) -> None:
        self.users = InMemoryUserRepository([ADMIN, ANA, BRUNO, CAIO])
        self.absences = InMemoryAbsenceRepository(absences, self.users)
        self.unit_of_work = FakeUnitOfWork()
        self.month_lock = FakeMonthLock()
        self.audit = FakeAuditLogger()
        self.notifications = FakeNotificationPublisher()

    def create_handler(self) -> CreateAbsenceHandler:
        return CreateAbsenceHandler(
            self.users,
            self.absences,
            FixedClock(NOW),
            RECIFE,
            self.unit_of_work,
            self.month_lock,
            self.audit,
            self.notifications,
        )

    def delete_handler(self) -> DeleteAbsenceHandler:
        return DeleteAbsenceHandler(
            self.absences, self.unit_of_work, self.month_lock, self.audit, self.notifications
        )

    def list_handler(self) -> ListAbsencesHandler:
        return ListAbsencesHandler(self.absences, self.users)

    def list_my_handler(self) -> ListMyAbsencesHandler:
        return ListMyAbsencesHandler(self.absences, self.users)


def create(
    start: date,
    end: date | None = None,
    user_id=ANA.id,
    kind: AbsenceKind = AbsenceKind.MEDICAL_CERTIFICATE,
) -> CreateAbsenceCommand:
    return CreateAbsenceCommand(
        user_id=user_id,
        kind=kind,
        start_date=start,
        end_date=end or start,
        note="Atestado",
        actor_id=ADMIN.id,
    )


def listing(**changes: object) -> ListAbsencesQuery:
    values: dict[str, object] = {
        "user_id": None,
        "kind": None,
        "date_from": None,
        "date_to": None,
        "search": None,
        "page": 1,
        "page_size": 10,
    }
    values.update(changes)
    return ListAbsencesQuery(**values)


async def test_create_stores_creator_and_clock_time() -> None:
    scenario = Scenario()

    result = await scenario.create_handler().handle(create(date(2026, 12, 7), date(2026, 12, 9)))

    stored = scenario.absences.absences[result.id]
    assert stored.created_by == ADMIN.id
    assert stored.created_at == NOW
    assert stored.note == "Atestado"
    assert result.total_days == 3
    assert result.employee.full_name == ANA.full_name
    assert scenario.unit_of_work.commits == 1


async def test_create_for_unknown_user_is_not_found() -> None:
    scenario = Scenario()

    with pytest.raises(UserNotFoundError):
        await scenario.create_handler().handle(create(date(2026, 12, 7), user_id=uuid4()))

    assert scenario.unit_of_work.commits == 0


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2026, 12, 9), date(2026, 12, 12)),
        (date(2026, 12, 1), date(2026, 12, 7)),
        (date(2026, 12, 8), date(2026, 12, 8)),
        (date(2026, 12, 1), date(2026, 12, 20)),
    ],
)
async def test_overlap_is_a_conflict(start: date, end: date) -> None:
    scenario = Scenario([make_absence(ANA.id, date(2026, 12, 7), date(2026, 12, 9))])

    with pytest.raises(AbsenceOverlapError):
        await scenario.create_handler().handle(create(start, end))

    assert scenario.unit_of_work.commits == 0


async def test_adjacent_periods_are_allowed() -> None:
    scenario = Scenario([make_absence(ANA.id, date(2026, 12, 7), date(2026, 12, 9))])

    await scenario.create_handler().handle(create(date(2026, 12, 10), date(2026, 12, 11)))
    await scenario.create_handler().handle(create(date(2026, 12, 4), date(2026, 12, 6)))

    assert len(scenario.absences.absences) == 3


async def test_overlap_of_other_employee_is_allowed() -> None:
    scenario = Scenario([make_absence(BRUNO.id, date(2026, 12, 7), date(2026, 12, 9))])

    await scenario.create_handler().handle(create(date(2026, 12, 7)))

    assert len(scenario.absences.absences) == 2


@pytest.mark.parametrize("offset", [366, -366])
async def test_start_beyond_365_days_is_out_of_range(offset: int) -> None:
    scenario = Scenario()

    with pytest.raises(AbsenceOutOfRangeError):
        await scenario.create_handler().handle(create(TODAY + timedelta(days=offset)))


@pytest.mark.parametrize("offset", [365, -365])
async def test_start_at_exact_limit_is_accepted(offset: int) -> None:
    scenario = Scenario()

    await scenario.create_handler().handle(create(TODAY + timedelta(days=offset)))

    assert scenario.unit_of_work.commits == 1


async def test_inactive_employee_is_accepted() -> None:
    scenario = Scenario()

    result = await scenario.create_handler().handle(create(date(2026, 12, 7), user_id=CAIO.id))

    assert result.user_id == CAIO.id


async def test_delete_removes_absence() -> None:
    absence = make_absence(ANA.id, date(2026, 12, 7))
    scenario = Scenario([absence])

    await scenario.delete_handler().handle(DeleteAbsenceCommand(absence_id=absence.id))

    assert scenario.absences.absences == {}
    assert scenario.unit_of_work.commits == 1


async def test_delete_unknown_is_not_found() -> None:
    scenario = Scenario()

    with pytest.raises(AbsenceNotFoundError):
        await scenario.delete_handler().handle(DeleteAbsenceCommand(absence_id=uuid4()))

    assert scenario.unit_of_work.commits == 0


def build_list() -> tuple[Scenario, dict[str, Absence]]:
    absences = {
        "ana_vacation": make_absence(ANA.id, date(2026, 11, 2), date(2026, 11, 6)),
        "ana_medical": make_absence(
            ANA.id, date(2026, 12, 7), date(2026, 12, 8), AbsenceKind.MEDICAL_CERTIFICATE
        ),
        "bruno_compensation": make_absence(
            BRUNO.id, date(2026, 12, 4), kind=AbsenceKind.COMPENSATION
        ),
        "bruno_vacation": make_absence(BRUNO.id, date(2026, 12, 28), date(2027, 1, 8)),
    }
    return Scenario(list(absences.values())), absences


async def test_list_orders_by_start_date_desc() -> None:
    scenario, absences = build_list()

    page = await scenario.list_handler().handle(listing())

    assert [item.id for item in page.items] == [
        absences["bruno_vacation"].id,
        absences["ana_medical"].id,
        absences["bruno_compensation"].id,
        absences["ana_vacation"].id,
    ]
    assert page.total_items == 4


async def test_list_filters_by_kind_and_employee() -> None:
    scenario, absences = build_list()

    by_kind = await scenario.list_handler().handle(listing(kind=AbsenceKind.VACATION))
    by_user = await scenario.list_handler().handle(listing(user_id=BRUNO.id))

    assert {item.id for item in by_kind.items} == {
        absences["ana_vacation"].id,
        absences["bruno_vacation"].id,
    }
    assert {item.employee.id for item in by_user.items} == {BRUNO.id}
    assert by_user.total_items == 2


async def test_list_filters_by_intersecting_period() -> None:
    scenario, absences = build_list()

    page = await scenario.list_handler().handle(
        listing(date_from=date(2026, 12, 8), date_to=date(2026, 12, 31))
    )

    assert {item.id for item in page.items} == {
        absences["ana_medical"].id,
        absences["bruno_vacation"].id,
    }


@pytest.mark.parametrize("search", ["ANA", "souza", "ana@punch", "50%"])
async def test_list_searches_by_name_or_email(search: str) -> None:
    scenario, _ = build_list()

    page = await scenario.list_handler().handle(listing(search=search))

    expected = BRUNO.id if search == "50%" else ANA.id
    assert {item.employee.id for item in page.items} == {expected}


async def test_list_paginates_and_resolves_users_in_one_batch() -> None:
    scenario, absences = build_list()

    second = await scenario.list_handler().handle(listing(page=2, page_size=3))

    assert [item.id for item in second.items] == [absences["ana_vacation"].id]
    assert second.total_pages == 2
    assert second.total_items == 4
    assert len(scenario.users.id_queries) == 1


async def test_list_my_returns_only_own_absences() -> None:
    scenario, _ = build_list()

    page = await scenario.list_my_handler().handle(
        ListMyAbsencesQuery(
            user_id=ANA.id, kind=None, date_from=None, date_to=None, page=1, page_size=10
        )
    )

    assert {item.user_id for item in page.items} == {ANA.id}
    assert page.total_items == 2

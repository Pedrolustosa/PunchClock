from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.commands.remove_role_command import RemoveRoleCommand
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.create_employee_handler import (
    CreateEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.get_employee_handler import GetEmployeeHandler
from punch_clock.modules.users.application.handlers.list_employees_handler import (
    ListEmployeesHandler,
)
from punch_clock.modules.users.application.handlers.list_managers_handler import (
    ListManagersHandler,
)
from punch_clock.modules.users.application.handlers.remove_role_handler import RemoveRoleHandler
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.application.handlers.update_employee_handler import (
    UpdateEmployeeHandler,
)
from punch_clock.modules.users.application.queries.get_employee_query import GetEmployeeQuery
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.queries.list_managers_query import ListManagersQuery
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.exceptions import (
    InvalidManagerError,
    ManagerCycleError,
    ManagerHasReportsError,
    SelfManagerError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.team_access import Actor, NotInTeamError
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeSessionRevoker,
    FakeTeamAccess,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    actor_of,
    make_user,
)
from tests.modules.audit.helpers import only_event

ADMIN = make_user(email="admin@punchclock.dev", full_name="Admin", roles=(UserRole.ADMIN,))
MANAGER_A = make_user(
    email="gestora.a@punchclock.dev",
    full_name="Gestora A",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
MANAGER_B = make_user(
    email="gestor.b@punchclock.dev",
    full_name="Gestor B",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
ANA = replace(make_user(email="ana@punchclock.dev", full_name="Ana"), manager_id=MANAGER_A.id)
BRUNO = replace(
    make_user(email="bruno@punchclock.dev", full_name="Bruno", is_active=False),
    manager_id=MANAGER_A.id,
)
CARLA = replace(make_user(email="carla@punchclock.dev", full_name="Carla"), manager_id=MANAGER_B.id)
DAVI = make_user(email="davi@punchclock.dev", full_name="Davi")
PEOPLE = [ADMIN, MANAGER_A, MANAGER_B, ANA, BRUNO, CARLA, DAVI]


class Scenario:
    def __init__(self, *people: User) -> None:
        self.users = InMemoryUserRepository(list(people or PEOPLE))
        self.audit = FakeAuditLogger()
        self.unit_of_work = FakeUnitOfWork()
        self.sessions = FakeSessionRevoker()

    def user(self, user: User) -> User:
        return self.users.users[user.id]

    def create(self) -> CreateEmployeeHandler:
        return CreateEmployeeHandler(
            self.users,
            InMemoryRoleRepository(),
            FakePasswordHasher(),
            FixedClock(datetime(2026, 12, 23, 12, 0, tzinfo=UTC)),
            self.unit_of_work,
            self.audit,
        )

    def update(self) -> UpdateEmployeeHandler:
        return UpdateEmployeeHandler(
            self.users, InMemoryRoleRepository(), self.unit_of_work, self.audit
        )

    def set_active(self) -> SetEmployeeActiveHandler:
        return SetEmployeeActiveHandler(self.users, self.sessions, self.unit_of_work, self.audit)

    def remove_role(self) -> RemoveRoleHandler:
        return RemoveRoleHandler(self.users, self.unit_of_work, self.audit)

    def list(self) -> ListEmployeesHandler:
        return ListEmployeesHandler(self.users, FakeTeamAccess(self.users))

    def get(self) -> GetEmployeeHandler:
        return GetEmployeeHandler(self.users, FakeTeamAccess(self.users))


def create_command(manager_id=None) -> CreateEmployeeCommand:
    return CreateEmployeeCommand(
        actor_roles=frozenset({"Admin"}),
        full_name="Nova Pessoa",
        email="nova@punchclock.dev",
        password="Secret123",
        roles=(UserRole.EMPLOYEE,),
        registration_number=None,
        job_title=None,
        department=None,
        actor_id=ADMIN.id,
        manager_id=manager_id,
    )


def update_command(target: User, **overrides: object) -> UpdateEmployeeCommand:
    values: dict[str, object] = {
        "employee_id": target.id,
        "actor_id": ADMIN.id,
        "full_name": target.full_name,
        "email": target.email,
        "roles": target.roles,
        "registration_number": target.registration_number,
        "job_title": target.job_title,
        "department": target.department,
        "manager_id": target.manager_id,
    }
    values.update(overrides)
    return UpdateEmployeeCommand(**{"actor_roles": frozenset({"Admin"}), **values})


def list_query(actor: Actor, **overrides: object) -> ListEmployeesQuery:
    values: dict[str, object] = {
        "search": None,
        "status": EmployeeStatus.ALL,
        "page": 1,
        "page_size": 10,
    }
    values.update(overrides)
    return ListEmployeesQuery(**values, actor=actor)


async def test_create_with_manager_returns_and_audits_manager_name() -> None:
    scenario = Scenario()

    result = await scenario.create().handle(create_command(MANAGER_A.id))

    assert (result.manager_id, result.manager_name) == (MANAGER_A.id, "Gestora A")
    assert scenario.users.users[result.id].manager_id == MANAGER_A.id
    event = only_event(scenario.audit, AuditAction.EMPLOYEE_CREATED)
    assert event.details["manager"] == "Gestora A"


async def test_create_without_manager_keeps_previous_details() -> None:
    scenario = Scenario()

    result = await scenario.create().handle(create_command())

    assert (result.manager_id, result.manager_name) == (None, None)
    assert "manager" not in only_event(scenario.audit, AuditAction.EMPLOYEE_CREATED).details


@pytest.mark.parametrize("manager", [uuid4(), DAVI.id, ADMIN.id])
async def test_create_rejects_invalid_manager(manager) -> None:
    scenario = Scenario()

    with pytest.raises(InvalidManagerError):
        await scenario.create().handle(create_command(manager))

    assert scenario.audit.events == []
    assert scenario.unit_of_work.commits == 0


async def test_create_rejects_inactive_manager() -> None:
    scenario = Scenario(ADMIN, replace(MANAGER_A, is_active=False))

    with pytest.raises(InvalidManagerError):
        await scenario.create().handle(create_command(MANAGER_A.id))


async def test_update_only_manager_counts_as_change() -> None:
    scenario = Scenario()

    result = await scenario.update().handle(update_command(ANA, manager_id=MANAGER_B.id))

    assert (result.manager_id, result.manager_name) == (MANAGER_B.id, "Gestor B")
    event = only_event(scenario.audit, AuditAction.EMPLOYEE_UPDATED)
    assert event.details == {"changes": {"manager": ["Gestora A", "Gestor B"]}}


async def test_update_null_removes_manager() -> None:
    scenario = Scenario()

    result = await scenario.update().handle(update_command(ANA, manager_id=None))

    assert (result.manager_id, result.manager_name) == (None, None)
    assert scenario.user(ANA).manager_id is None
    event = only_event(scenario.audit, AuditAction.EMPLOYEE_UPDATED)
    assert event.details == {"changes": {"manager": ["Gestora A", None]}}


async def test_update_assigning_first_manager_records_null_before() -> None:
    scenario = Scenario()

    await scenario.update().handle(update_command(DAVI, manager_id=MANAGER_A.id))

    event = only_event(scenario.audit, AuditAction.EMPLOYEE_UPDATED)
    assert event.details == {"changes": {"manager": [None, "Gestora A"]}}


async def test_update_with_same_manager_records_nothing() -> None:
    scenario = Scenario()

    result = await scenario.update().handle(update_command(ANA))

    assert result.manager_name == "Gestora A"
    assert scenario.audit.events == []


async def test_update_keeps_manager_that_became_invalid_when_unchanged() -> None:
    scenario = Scenario()
    scenario.users.users[MANAGER_A.id] = replace(MANAGER_A, roles=(UserRole.EMPLOYEE,))

    result = await scenario.update().handle(update_command(ANA, job_title="Dev"))

    assert result.manager_id == MANAGER_A.id


async def test_update_rejects_self_manager() -> None:
    scenario = Scenario()

    with pytest.raises(SelfManagerError):
        await scenario.update().handle(update_command(MANAGER_A, manager_id=MANAGER_A.id))


async def test_update_rejects_cycle() -> None:
    scenario = Scenario()
    scenario.users.users[MANAGER_B.id] = replace(MANAGER_B, manager_id=MANAGER_A.id)

    with pytest.raises(ManagerCycleError):
        await scenario.update().handle(update_command(MANAGER_A, manager_id=MANAGER_B.id))

    assert scenario.user(MANAGER_A).manager_id is None
    assert scenario.audit.events == []


async def test_update_rejects_indirect_cycle() -> None:
    middle = replace(
        make_user(email="meio@punchclock.dev", roles=(UserRole.MANAGER,)), manager_id=MANAGER_A.id
    )
    bottom = replace(MANAGER_B, manager_id=middle.id)
    scenario = Scenario(ADMIN, MANAGER_A, middle, bottom)

    with pytest.raises(ManagerCycleError):
        await scenario.update().handle(update_command(MANAGER_A, manager_id=bottom.id))


async def test_update_accepts_manager_of_a_manager() -> None:
    scenario = Scenario()

    result = await scenario.update().handle(update_command(MANAGER_A, manager_id=MANAGER_B.id))

    assert result.manager_name == "Gestor B"


async def test_removing_manager_role_with_active_reports_is_refused() -> None:
    scenario = Scenario()

    with pytest.raises(ManagerHasReportsError):
        await scenario.update().handle(update_command(MANAGER_A, roles=(UserRole.EMPLOYEE,)))

    assert scenario.user(MANAGER_A).is_manager is True


async def test_removing_manager_role_with_only_inactive_reports_is_allowed() -> None:
    scenario = Scenario(ADMIN, MANAGER_A, BRUNO)

    result = await scenario.update().handle(update_command(MANAGER_A, roles=(UserRole.EMPLOYEE,)))

    assert result.roles == [UserRole.EMPLOYEE]


async def test_remove_role_endpoint_refuses_manager_with_reports() -> None:
    scenario = Scenario()

    with pytest.raises(ManagerHasReportsError):
        await scenario.remove_role().handle(
            RemoveRoleCommand(user_id=MANAGER_A.id, role=UserRole.MANAGER, actor_id=ADMIN.id)
        )
    result = await scenario.remove_role().handle(
        RemoveRoleCommand(user_id=MANAGER_A.id, role=UserRole.EMPLOYEE, actor_id=ADMIN.id)
    )

    assert result.roles == [UserRole.MANAGER]


async def test_remove_role_after_reassigning_reports() -> None:
    scenario = Scenario()
    await scenario.update().handle(update_command(ANA, manager_id=MANAGER_B.id))

    result = await scenario.remove_role().handle(
        RemoveRoleCommand(user_id=MANAGER_A.id, role=UserRole.MANAGER, actor_id=ADMIN.id)
    )

    assert result.roles == [UserRole.EMPLOYEE]


async def test_deactivating_manager_with_active_reports_is_refused() -> None:
    scenario = Scenario()

    with pytest.raises(ManagerHasReportsError):
        await scenario.set_active().handle(
            SetEmployeeActiveCommand(employee_id=MANAGER_A.id, actor_id=ADMIN.id, is_active=False)
        )

    assert scenario.user(MANAGER_A).is_active is True
    assert scenario.sessions.revoked == []


async def test_deactivating_manager_after_reassigning() -> None:
    scenario = Scenario()
    await scenario.update().handle(update_command(ANA, manager_id=None))

    result = await scenario.set_active().handle(
        SetEmployeeActiveCommand(employee_id=MANAGER_A.id, actor_id=ADMIN.id, is_active=False)
    )

    assert result.is_active is False


async def test_admin_lists_everyone_with_manager_names() -> None:
    scenario = Scenario()

    result = await scenario.list().handle(list_query(actor_of(ADMIN)))

    names = {item.full_name: item.manager_name for item in result.items}
    assert result.total_items == len(PEOPLE)
    assert names["Ana"] == "Gestora A"
    assert names["Carla"] == "Gestor B"
    assert names["Davi"] is None


async def test_admin_filters_by_manager() -> None:
    scenario = Scenario()

    result = await scenario.list().handle(list_query(actor_of(ADMIN), manager_id=MANAGER_A.id))

    assert [item.full_name for item in result.items] == ["Ana", "Bruno"]


async def test_manager_lists_only_direct_reports() -> None:
    neta = replace(make_user(email="neta@punchclock.dev", full_name="Neta"), manager_id=ANA.id)
    scenario = Scenario(*PEOPLE, neta)

    result = await scenario.list().handle(list_query(actor_of(MANAGER_A)))
    active = await scenario.list().handle(
        list_query(actor_of(MANAGER_A), status=EmployeeStatus.ACTIVE)
    )

    assert [item.full_name for item in result.items] == ["Ana", "Bruno"]
    assert result.total_items == 2
    assert [item.full_name for item in active.items] == ["Ana"]


async def test_manager_cannot_widen_list_with_manager_filter() -> None:
    scenario = Scenario()

    result = await scenario.list().handle(list_query(actor_of(MANAGER_A), manager_id=MANAGER_B.id))

    assert [item.full_name for item in result.items] == ["Ana", "Bruno"]


async def test_user_without_team_lists_nobody() -> None:
    result = await Scenario().list().handle(list_query(actor_of(DAVI)))

    assert (result.items, result.total_items) == ([], 0)


async def test_manager_sees_detail_only_of_own_team() -> None:
    scenario = Scenario()

    ana = await scenario.get().handle(GetEmployeeQuery(ANA.id, actor=actor_of(MANAGER_A)))
    with pytest.raises(NotInTeamError):
        await scenario.get().handle(GetEmployeeQuery(CARLA.id, actor=actor_of(MANAGER_A)))
    with pytest.raises(NotInTeamError):
        await scenario.get().handle(GetEmployeeQuery(uuid4(), actor=actor_of(MANAGER_A)))

    assert ana.manager_name == "Gestora A"


async def test_admin_detail_of_unknown_is_not_found() -> None:
    with pytest.raises(UserNotFoundError):
        await Scenario().get().handle(GetEmployeeQuery(uuid4(), actor=actor_of(ADMIN)))


async def test_list_managers_returns_active_managers_by_name() -> None:
    scenario = Scenario(*PEOPLE, replace(make_user(email="z@x.dev"), roles=(UserRole.MANAGER,)))
    scenario.users.users[MANAGER_B.id] = replace(MANAGER_B, is_active=False)

    result = await ListManagersHandler(scenario.users).handle(ListManagersQuery())

    assert [(item.full_name, item.email) for item in result.items] == [
        ("Gestora A", "gestora.a@punchclock.dev"),
        ("John Doe", "z@x.dev"),
    ]
    assert result.model_dump(by_alias=True)["items"][0].keys() == {"id", "fullName", "email"}


async def test_remove_manager_role_keeps_reports_when_still_a_senior_manager() -> None:
    lead = replace(MANAGER_A, roles=(UserRole.SENIOR_MANAGER, UserRole.MANAGER))
    scenario = Scenario(ADMIN, lead, ANA)

    result = await scenario.remove_role().handle(
        RemoveRoleCommand(user_id=lead.id, role=UserRole.MANAGER, actor_id=ADMIN.id)
    )

    assert result.roles == [UserRole.SENIOR_MANAGER]


async def test_remove_senior_manager_role_with_reports_is_refused() -> None:
    lead = replace(MANAGER_A, roles=(UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE))
    scenario = Scenario(ADMIN, lead, ANA)

    with pytest.raises(ManagerHasReportsError):
        await scenario.remove_role().handle(
            RemoveRoleCommand(user_id=lead.id, role=UserRole.SENIOR_MANAGER, actor_id=ADMIN.id)
        )


async def test_senior_manager_can_be_assigned_as_manager() -> None:
    lead = replace(MANAGER_B, roles=(UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE))
    scenario = Scenario(ADMIN, MANAGER_A, lead, ANA)

    result = await scenario.update().handle(update_command(MANAGER_A, manager_id=lead.id))

    assert result.manager_id == lead.id

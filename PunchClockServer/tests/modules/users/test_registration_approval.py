import pytest
from pydantic import ValidationError

from punch_clock.modules.users.application.commands.approve_registration_command import (
    ApproveRegistrationCommand,
)
from punch_clock.modules.users.application.commands.reject_registration_command import (
    RejectRegistrationCommand,
)
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.handlers.approve_employee_handler import (
    ApproveEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.list_employees_handler import (
    ListEmployeesHandler,
)
from punch_clock.modules.users.application.handlers.reject_employee_handler import (
    RejectEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.application.queries.list_employees_query import (
    ListEmployeesQuery,
)
from punch_clock.modules.users.application.requests.list_employees_request import (
    ListEmployeesRequest,
)
from punch_clock.modules.users.application.requests.reject_registration_request import (
    RejectRegistrationRequest,
)
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.exceptions import (
    RegistrationNotApprovedError,
    RegistrationNotPendingError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.exceptions import ConflictError
from punch_clock.shared.team_access import Actor
from tests.fakes import (
    FakeAuditLogger,
    FakeSessionRevoker,
    FakeTeamAccess,
    FakeUnitOfWork,
    InMemoryUserRepository,
    actor_of,
    admin_actor,
    make_user,
)
from tests.shared.test_route_access import allowed, guarded_routes

HR = make_user(email="rh@empresa.com", full_name="Rita RH", roles=(UserRole.HR,))
MANAGER = make_user(email="gestor@empresa.com", full_name="Gil Gestor", roles=(UserRole.MANAGER,))
PENDING = make_user(
    email="novo@empresa.com",
    full_name="Nina Nova",
    is_active=False,
    registration_status=RegistrationStatus.PENDING,
    manager_id=MANAGER.id,
)
REJECTED = make_user(
    email="recusado@empresa.com",
    full_name="Rui Recusado",
    is_active=False,
    registration_status=RegistrationStatus.REJECTED,
)
APPROVED = make_user(email="ana@empresa.com", full_name="Ana Aprovada", manager_id=MANAGER.id)


def approve_handler(
    *users,
) -> tuple[ApproveEmployeeHandler, InMemoryUserRepository, FakeUnitOfWork, FakeAuditLogger]:
    repository = InMemoryUserRepository(list(users))
    unit_of_work = FakeUnitOfWork()
    audit = FakeAuditLogger()
    return ApproveEmployeeHandler(repository, unit_of_work, audit), repository, unit_of_work, audit


def reject_handler(
    *users,
) -> tuple[RejectEmployeeHandler, InMemoryUserRepository, FakeUnitOfWork, FakeAuditLogger]:
    repository = InMemoryUserRepository(list(users))
    unit_of_work = FakeUnitOfWork()
    audit = FakeAuditLogger()
    handler = RejectEmployeeHandler(repository, FakeSessionRevoker(), unit_of_work, audit)
    return handler, repository, unit_of_work, audit


async def test_approval_activates_the_account_in_one_commit() -> None:
    handler, users, unit_of_work, audit = approve_handler(PENDING)

    result = await handler.handle(
        ApproveRegistrationCommand(employee_id=PENDING.id, actor=actor_of(HR))
    )

    stored = await users.get_by_id(PENDING.id)
    assert stored is not None
    assert stored.registration_status == RegistrationStatus.APPROVED
    assert stored.is_active is True
    assert result.registration_status == RegistrationStatus.APPROVED
    assert unit_of_work.commits == 1
    [event] = audit.events
    assert event.action == AuditAction.EMPLOYEE_REGISTRATION_APPROVED
    assert event.entity_type == "Employee"
    assert event.actor_id == HR.id
    assert event.subject_user_id == PENDING.id
    assert "hashed:" not in repr(event.details)


async def test_rejection_keeps_the_account_inactive_and_records_the_reason() -> None:
    handler, users, unit_of_work, audit = reject_handler(PENDING)

    await handler.handle(
        RejectRegistrationCommand(
            employee_id=PENDING.id, reason="Não é funcionário", actor=admin_actor()
        )
    )

    stored = await users.get_by_id(PENDING.id)
    assert stored is not None
    assert stored.registration_status == RegistrationStatus.REJECTED
    assert stored.is_active is False
    assert unit_of_work.commits == 1
    [event] = audit.events
    assert event.action == AuditAction.EMPLOYEE_REGISTRATION_REJECTED
    assert event.details == {
        "email": PENDING.email,
        "hasNote": True,
        "noteLength": len("Não é funcionário"),
    }
    assert "hashed:" not in repr(event.details)


async def test_rejection_reason_is_optional_and_truncated() -> None:
    handler, _, _, audit = reject_handler(PENDING)

    await handler.handle(
        RejectRegistrationCommand(employee_id=PENDING.id, reason="x" * 300, actor=admin_actor())
    )

    assert audit.events[0].details["noteLength"] == 200
    handler, _, _, audit = reject_handler(PENDING)
    await handler.handle(RejectRegistrationCommand(employee_id=PENDING.id, actor=admin_actor()))
    assert (audit.events[0].details["hasNote"], audit.events[0].details["noteLength"]) == (False, 0)


def test_reject_request_limits_and_normalizes_the_reason() -> None:
    assert RejectRegistrationRequest(reason="   ").reason is None
    assert RejectRegistrationRequest(reason=" ok ").reason == "ok"
    assert RejectRegistrationRequest().reason is None
    with pytest.raises(ValidationError):
        RejectRegistrationRequest(reason="x" * 201)


@pytest.mark.parametrize("target", [APPROVED, REJECTED])
async def test_only_pending_registrations_can_be_decided(target) -> None:
    approve, _, approve_commits, approve_audit = approve_handler(target)
    reject, _, reject_commits, reject_audit = reject_handler(target)

    with pytest.raises(RegistrationNotPendingError) as approve_error:
        await approve.handle(ApproveRegistrationCommand(employee_id=target.id, actor=actor_of(HR)))
    with pytest.raises(RegistrationNotPendingError):
        await reject.handle(RejectRegistrationCommand(employee_id=target.id, actor=actor_of(HR)))

    assert isinstance(approve_error.value, ConflictError)
    assert approve_commits.commits == reject_commits.commits == 0
    assert approve_audit.events == reject_audit.events == []


async def test_deciding_an_unknown_employee_is_not_found() -> None:
    handler, _, _, _ = approve_handler()

    with pytest.raises(UserNotFoundError):
        await handler.handle(ApproveRegistrationCommand(employee_id=PENDING.id, actor=actor_of(HR)))


@pytest.mark.parametrize("target", [PENDING, REJECTED])
@pytest.mark.parametrize("is_active", [True, False])
async def test_activation_of_unapproved_accounts_is_a_conflict(target, is_active: bool) -> None:
    users = InMemoryUserRepository([target])
    unit_of_work = FakeUnitOfWork()
    handler = SetEmployeeActiveHandler(users, FakeSessionRevoker(), unit_of_work, FakeAuditLogger())

    with pytest.raises(RegistrationNotApprovedError) as error:
        await handler.handle(
            SetEmployeeActiveCommand(
                employee_id=target.id, actor_id=admin_actor().user_id, is_active=is_active
            )
        )

    assert isinstance(error.value, ConflictError)
    assert "approve" in error.value.message.lower()
    assert (await users.get_by_id(target.id)) == target
    assert unit_of_work.commits == 0


@pytest.mark.parametrize("path", ["approve", "reject"])
async def test_only_hr_and_admin_decide_registrations(path: str) -> None:
    routes = {(method, route.path): route for method, _, route in guarded_routes()}
    route = routes[("POST", f"/api/employees/{{employee_id}}/{path}")]

    assert await allowed(route, ("HR",)) is True
    assert await allowed(route, ("Admin",)) is True
    for roles in [("SeniorManager",), ("Manager",), ("Employee",)]:
        assert await allowed(route, roles) is False, roles


def list_query(actor: Actor, status: RegistrationStatus | None = None) -> ListEmployeesQuery:
    extra = {"registration_status": status} if status else {}
    return ListEmployeesQuery(
        search=None, status=EmployeeStatus.ALL, page=1, page_size=50, actor=actor, **extra
    )


async def listed(actor: Actor, status: RegistrationStatus | None = None) -> list[str]:
    users = InMemoryUserRepository([HR, MANAGER, PENDING, REJECTED, APPROVED])
    result = await ListEmployeesHandler(users, FakeTeamAccess(users)).handle(
        list_query(actor, status)
    )
    return [item.email for item in result.items]


async def test_list_shows_only_approved_by_default_with_the_status_field() -> None:
    users = InMemoryUserRepository([HR, MANAGER, PENDING, REJECTED, APPROVED])

    result = await ListEmployeesHandler(users, FakeTeamAccess(users)).handle(
        list_query(actor_of(HR))
    )

    assert {item.email for item in result.items} == {HR.email, MANAGER.email, APPROVED.email}
    assert {item.registration_status for item in result.items} == {RegistrationStatus.APPROVED}
    assert result.total_items == 3


async def test_company_staff_filter_pending_registrations() -> None:
    assert await listed(actor_of(HR), RegistrationStatus.PENDING) == [PENDING.email]
    assert await listed(admin_actor(), RegistrationStatus.REJECTED) == [REJECTED.email]


@pytest.mark.parametrize(
    "roles", [(UserRole.MANAGER,), (UserRole.SENIOR_MANAGER, UserRole.MANAGER)]
)
async def test_managers_never_see_pending_registrations(roles) -> None:
    actor = Actor(user_id=MANAGER.id, roles=frozenset(role.value for role in roles))

    assert await listed(actor) == [APPROVED.email]
    assert await listed(actor, RegistrationStatus.PENDING) == [APPROVED.email]


def test_list_request_accepts_the_registration_status_filter() -> None:
    assert ListEmployeesRequest().registration_status is None
    assert (
        ListEmployeesRequest.model_validate({"registrationStatus": "Pending"}).registration_status
        == RegistrationStatus.PENDING
    )
    with pytest.raises(ValidationError):
        ListEmployeesRequest.model_validate({"registrationStatus": "Unknown"})

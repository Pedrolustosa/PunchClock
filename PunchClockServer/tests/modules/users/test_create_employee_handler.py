from datetime import UTC, datetime

import pytest

from punch_clock.modules.roles.domain.exceptions import RoleNotFoundError
from punch_clock.modules.users.application.commands.create_employee_command import (
    CreateEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.create_employee_handler import (
    CreateEmployeeHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    AdminRoleChangeForbiddenError,
    EmailAlreadyRegisteredError,
    RegistrationNumberAlreadyExistsError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    make_user,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


def build(
    existing: list[User] | None = None,
    roles: InMemoryRoleRepository | None = None,
) -> tuple[CreateEmployeeHandler, InMemoryUserRepository, FakeUnitOfWork]:
    users = InMemoryUserRepository(existing)
    unit_of_work = FakeUnitOfWork()
    handler = CreateEmployeeHandler(
        users,
        roles or InMemoryRoleRepository(),
        FakePasswordHasher(),
        FixedClock(NOW),
        unit_of_work,
        FakeAuditLogger(),
    )
    return handler, users, unit_of_work


def command(**overrides: object) -> CreateEmployeeCommand:
    values: dict[str, object] = {
        "full_name": " Maria Silva ",
        "email": " Maria@PunchClock.dev ",
        "password": "Secret123",
        "roles": (UserRole.EMPLOYEE, UserRole.ADMIN),
        "registration_number": "EMP-001",
        "job_title": "Analyst",
        "department": "Finance",
    }
    values.update(overrides)
    return CreateEmployeeCommand(**{"actor_roles": frozenset({"Admin"}), **values})


async def test_creates_active_employee_with_roles_and_details() -> None:
    handler, users, unit_of_work = build()

    result = await handler.handle(command())

    stored = await users.get_by_id(result.id)
    assert stored is not None
    assert stored.is_active is True
    assert stored.full_name == "Maria Silva"
    assert stored.email == "maria@punchclock.dev"
    assert stored.password_hash == "hashed:Secret123"
    assert stored.roles == (UserRole.EMPLOYEE, UserRole.ADMIN)
    assert stored.registration_number == "EMP-001"
    assert stored.job_title == "Analyst"
    assert stored.department == "Finance"
    assert stored.created_at == NOW
    assert result.is_active is True
    assert unit_of_work.commits == 1


async def test_duplicate_email_is_a_conflict() -> None:
    handler, users, unit_of_work = build([make_user(email="maria@punchclock.dev")])

    with pytest.raises(EmailAlreadyRegisteredError):
        await handler.handle(command())

    assert len(users.users) == 1
    assert unit_of_work.commits == 0


async def test_duplicate_registration_number_ignores_case() -> None:
    handler, users, unit_of_work = build(
        [make_user(email="other@punchclock.dev", registration_number="EMP-001")]
    )

    with pytest.raises(RegistrationNumberAlreadyExistsError):
        await handler.handle(command(registration_number="emp-001"))

    assert len(users.users) == 1
    assert unit_of_work.commits == 0


async def test_unknown_role_fails() -> None:
    handler, users, unit_of_work = build(roles=InMemoryRoleRepository(["Employee"]))

    with pytest.raises(RoleNotFoundError):
        await handler.handle(command(roles=(UserRole.ADMIN,)))

    assert users.users == {}
    assert unit_of_work.commits == 0


async def test_hr_creates_employees_with_any_role_but_admin() -> None:
    handler, users, unit_of_work = build()
    roles = (UserRole.EMPLOYEE, UserRole.SENIOR_MANAGER, UserRole.HR)

    result = await handler.handle(command(roles=roles, actor_roles=frozenset({"HR", "Employee"})))

    stored = await users.get_by_id(result.id)
    assert stored is not None and stored.roles == roles
    assert unit_of_work.commits == 1


async def test_hr_cannot_create_an_admin() -> None:
    handler, users, unit_of_work = build()

    with pytest.raises(AdminRoleChangeForbiddenError):
        await handler.handle(command(actor_roles=frozenset({"HR", "Employee"})))

    assert users.users == {}
    assert unit_of_work.commits == 0


async def test_hr_creating_an_admin_is_refused_before_identity_checks() -> None:
    taken = make_user(email="maria@punchclock.dev", registration_number="EMP-001")
    handler, users, unit_of_work = build(existing=[taken])

    with pytest.raises(AdminRoleChangeForbiddenError):
        await handler.handle(command(actor_roles=frozenset({"HR", "Employee"})))

    assert list(users.users) == [taken.id]
    assert unit_of_work.commits == 0

from uuid import uuid4

import pytest

from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.update_employee_handler import (
    UpdateEmployeeHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    CannotRemoveOwnAdminRoleError,
    EmailAlreadyRegisteredError,
    LastActiveAdminError,
    RegistrationNumberAlreadyExistsError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakeUnitOfWork,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    make_user,
)

ADMIN = make_user(email="admin@punchclock.dev", roles=(UserRole.ADMIN,), full_name="Admin")


def build(*existing: User) -> tuple[UpdateEmployeeHandler, InMemoryUserRepository, FakeUnitOfWork]:
    users = InMemoryUserRepository([ADMIN, *existing])
    unit_of_work = FakeUnitOfWork()
    return (
        UpdateEmployeeHandler(users, InMemoryRoleRepository(), unit_of_work, FakeAuditLogger()),
        users,
        unit_of_work,
    )


def command(target: User, actor: User = ADMIN, **overrides: object) -> UpdateEmployeeCommand:
    values: dict[str, object] = {
        "employee_id": target.id,
        "actor_id": actor.id,
        "full_name": target.full_name,
        "email": target.email,
        "roles": target.roles,
        "registration_number": target.registration_number,
        "job_title": None,
        "department": None,
    }
    values.update(overrides)
    return UpdateEmployeeCommand(**values)


async def test_updates_employee_data_without_touching_password() -> None:
    employee = make_user(email="ana@punchclock.dev", password="Secret123")
    handler, users, unit_of_work = build(employee)

    result = await handler.handle(
        command(
            employee,
            full_name=" Ana Lima ",
            email="ANA.LIMA@punchclock.dev",
            roles=(UserRole.USER, UserRole.ADMIN),
            registration_number="EMP-9",
            job_title="Manager",
            department="Sales",
        )
    )

    stored = await users.get_by_id(employee.id)
    assert stored is not None
    assert stored.full_name == "Ana Lima"
    assert stored.email == "ana.lima@punchclock.dev"
    assert stored.roles == (UserRole.USER, UserRole.ADMIN)
    assert stored.registration_number == "EMP-9"
    assert stored.job_title == "Manager"
    assert stored.department == "Sales"
    assert stored.password_hash == "hashed:Secret123"
    assert stored.is_active is True
    assert result.job_title == "Manager"
    assert unit_of_work.commits == 1


async def test_own_email_and_registration_number_are_not_conflicts() -> None:
    employee = make_user(email="ana@punchclock.dev", registration_number="EMP-1")
    handler, _, unit_of_work = build(employee)

    await handler.handle(command(employee, registration_number="EMP-1"))

    assert unit_of_work.commits == 1


async def test_email_of_another_user_is_a_conflict() -> None:
    employee = make_user(email="ana@punchclock.dev")
    other = make_user(email="bia@punchclock.dev")
    handler, _, unit_of_work = build(employee, other)

    with pytest.raises(EmailAlreadyRegisteredError):
        await handler.handle(command(employee, email="Bia@PunchClock.dev"))

    assert unit_of_work.commits == 0


async def test_registration_number_of_another_user_is_a_conflict() -> None:
    employee = make_user(email="ana@punchclock.dev")
    other = make_user(email="bia@punchclock.dev", registration_number="EMP-2")
    handler, _, unit_of_work = build(employee, other)

    with pytest.raises(RegistrationNumberAlreadyExistsError):
        await handler.handle(command(employee, registration_number="EMP-2"))

    assert unit_of_work.commits == 0


async def test_unknown_employee_is_not_found() -> None:
    handler, _, unit_of_work = build()
    ghost = make_user(email="ghost@punchclock.dev")

    with pytest.raises(UserNotFoundError):
        await handler.handle(command(ghost, employee_id=uuid4()))

    assert unit_of_work.commits == 0


async def test_admin_cannot_remove_own_admin_role() -> None:
    other_admin = make_user(email="other@punchclock.dev", roles=(UserRole.ADMIN,))
    handler, users, unit_of_work = build(other_admin)

    with pytest.raises(CannotRemoveOwnAdminRoleError):
        await handler.handle(command(ADMIN, roles=(UserRole.USER,)))

    stored = await users.get_by_id(ADMIN.id)
    assert stored is not None
    assert stored.roles == (UserRole.ADMIN,)
    assert unit_of_work.commits == 0


async def test_cannot_remove_admin_role_from_last_active_admin() -> None:
    actor = make_user(email="actor@punchclock.dev", roles=(UserRole.ADMIN,), is_active=False)
    users = InMemoryUserRepository([ADMIN, actor])
    unit_of_work = FakeUnitOfWork()
    handler = UpdateEmployeeHandler(
        users, InMemoryRoleRepository(), unit_of_work, FakeAuditLogger()
    )

    with pytest.raises(LastActiveAdminError):
        await handler.handle(command(ADMIN, actor=actor, roles=(UserRole.USER,)))

    assert unit_of_work.commits == 0


async def test_admin_role_can_be_removed_when_another_admin_is_active() -> None:
    other_admin = make_user(email="other@punchclock.dev", roles=(UserRole.ADMIN,))
    handler, users, unit_of_work = build(other_admin)

    await handler.handle(command(other_admin, roles=(UserRole.USER,)))

    stored = await users.get_by_id(other_admin.id)
    assert stored is not None
    assert stored.roles == (UserRole.USER,)
    assert unit_of_work.commits == 1

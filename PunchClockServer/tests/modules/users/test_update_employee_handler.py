from dataclasses import replace
from uuid import uuid4

import pytest

from punch_clock.modules.users.application.commands.update_employee_command import (
    UpdateEmployeeCommand,
)
from punch_clock.modules.users.application.handlers.update_employee_handler import (
    UpdateEmployeeHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    AdminRoleChangeForbiddenError,
    CannotRemoveOwnAdminRoleError,
    EmailAlreadyRegisteredError,
    LastActiveAdminError,
    ManagerHasReportsError,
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
    return UpdateEmployeeCommand(**{"actor_roles": frozenset({"Admin"}), **values})


async def test_updates_employee_data_without_touching_password() -> None:
    employee = make_user(email="ana@punchclock.dev", password="Secret123")
    handler, users, unit_of_work = build(employee)

    result = await handler.handle(
        command(
            employee,
            full_name=" Ana Lima ",
            email="ANA.LIMA@punchclock.dev",
            roles=(UserRole.EMPLOYEE, UserRole.ADMIN),
            registration_number="EMP-9",
            job_title="Manager",
            department="Sales",
        )
    )

    stored = await users.get_by_id(employee.id)
    assert stored is not None
    assert stored.full_name == "Ana Lima"
    assert stored.email == "ana.lima@punchclock.dev"
    assert stored.roles == (UserRole.EMPLOYEE, UserRole.ADMIN)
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
        await handler.handle(command(ADMIN, roles=(UserRole.EMPLOYEE,)))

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
        await handler.handle(command(ADMIN, actor=actor, roles=(UserRole.EMPLOYEE,)))

    assert unit_of_work.commits == 0


async def test_admin_role_can_be_removed_when_another_admin_is_active() -> None:
    other_admin = make_user(email="other@punchclock.dev", roles=(UserRole.ADMIN,))
    handler, users, unit_of_work = build(other_admin)

    await handler.handle(command(other_admin, roles=(UserRole.EMPLOYEE,)))

    stored = await users.get_by_id(other_admin.id)
    assert stored is not None
    assert stored.roles == (UserRole.EMPLOYEE,)
    assert unit_of_work.commits == 1


HR_ROLES = frozenset({"HR", "Employee"})


async def test_hr_edits_employees_and_promotes_them_to_senior_manager() -> None:
    employee = make_user(email="ana@punchclock.dev")
    handler, users, unit_of_work = build(employee)
    roles = (UserRole.EMPLOYEE, UserRole.SENIOR_MANAGER)

    await handler.handle(command(employee, full_name="Ana Lima", roles=roles, actor_roles=HR_ROLES))

    stored = await users.get_by_id(employee.id)
    assert stored is not None and stored.full_name == "Ana Lima" and stored.roles == roles
    assert unit_of_work.commits == 1


async def test_hr_cannot_grant_the_admin_role() -> None:
    employee = make_user(email="ana@punchclock.dev")
    handler, users, unit_of_work = build(employee)

    with pytest.raises(AdminRoleChangeForbiddenError):
        await handler.handle(
            command(employee, roles=(UserRole.EMPLOYEE, UserRole.ADMIN), actor_roles=HR_ROLES)
        )

    assert (await users.get_by_id(employee.id)) == employee
    assert unit_of_work.commits == 0


@pytest.mark.parametrize(
    "roles", [(UserRole.EMPLOYEE,), (UserRole.ADMIN, UserRole.HR), (UserRole.ADMIN,)]
)
async def test_hr_cannot_change_the_roles_of_an_admin(roles: tuple[UserRole, ...]) -> None:
    other = make_user(email="root@punchclock.dev", roles=(UserRole.ADMIN, UserRole.EMPLOYEE))
    handler, _, unit_of_work = build(other)

    with pytest.raises(AdminRoleChangeForbiddenError):
        await handler.handle(command(other, roles=roles, actor_roles=HR_ROLES))

    assert unit_of_work.commits == 0


async def test_hr_may_edit_the_profile_of_an_admin_keeping_roles() -> None:
    other = make_user(email="root@punchclock.dev", roles=(UserRole.ADMIN, UserRole.EMPLOYEE))
    handler, users, _ = build(other)

    await handler.handle(command(other, full_name="Root Admin", actor_roles=HR_ROLES))

    stored = await users.get_by_id(other.id)
    assert stored is not None and stored.full_name == "Root Admin"


async def test_switching_manager_to_senior_manager_keeps_reports() -> None:
    lead = make_user(email="lead@punchclock.dev", roles=(UserRole.MANAGER, UserRole.EMPLOYEE))
    report = replace(make_user(email="report@punchclock.dev"), manager_id=lead.id)
    handler, users, _ = build(lead, report)

    await handler.handle(command(lead, roles=(UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE)))

    stored = await users.get_by_id(lead.id)
    assert stored is not None and stored.roles == (UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE)


async def test_dropping_every_leader_role_with_reports_fails() -> None:
    lead = make_user(
        email="lead@punchclock.dev", roles=(UserRole.SENIOR_MANAGER, UserRole.EMPLOYEE)
    )
    report = replace(make_user(email="report@punchclock.dev"), manager_id=lead.id)
    handler, _, _ = build(lead, report)

    with pytest.raises(ManagerHasReportsError):
        await handler.handle(command(lead, roles=(UserRole.EMPLOYEE,)))

import pytest

from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.users.domain.exceptions import EmailAlreadyRegisteredError
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeUnitOfWork,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    make_user,
    open_limiter,
)


def build_handler(users: InMemoryUserRepository, unit_of_work: FakeUnitOfWork) -> RegisterHandler:
    return RegisterHandler(
        users,
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        unit_of_work,
        FakeAuditLogger(),
        open_limiter(),
        enabled=True,
    )


async def test_register_creates_user_as_regular_employee() -> None:
    users = InMemoryUserRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(users, unit_of_work)

    result = await handler.handle(
        RegisterCommand(
            full_name="  Jane Roe ",
            email="Jane@PunchClock.dev",
            phone_number=" ",
            password="Secret123",
        )
    )

    stored = await users.get_by_email("jane@punchclock.dev")
    assert stored is not None
    assert stored.full_name == "Jane Roe"
    assert stored.phone_number is None
    assert stored.password_hash == "hashed:Secret123"
    assert stored.roles == (UserRole.EMPLOYEE,)
    assert result.roles == [UserRole.EMPLOYEE]
    assert unit_of_work.commits == 1


async def test_register_fails_when_email_already_exists() -> None:
    users = InMemoryUserRepository([make_user(email="john@punchclock.dev")])
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(users, unit_of_work)

    with pytest.raises(EmailAlreadyRegisteredError):
        await handler.handle(
            RegisterCommand(
                full_name="John",
                email="JOHN@punchclock.dev",
                phone_number=None,
                password="Secret123",
            )
        )

    assert unit_of_work.commits == 0
    assert len(users.users) == 1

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
)


def build_handler(users: InMemoryUserRepository, unit_of_work: FakeUnitOfWork) -> RegisterHandler:
    return RegisterHandler(
        users, InMemoryRoleRepository(), FakePasswordHasher(), unit_of_work, FakeAuditLogger()
    )


async def test_register_creates_user_with_chosen_role() -> None:
    users = InMemoryUserRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(users, unit_of_work)

    result = await handler.handle(
        RegisterCommand(
            full_name="  Jane Roe ",
            email="Jane@PunchClock.dev",
            phone_number=" ",
            password="Secret123",
            role=UserRole.ADMIN,
        )
    )

    stored = await users.get_by_email("jane@punchclock.dev")
    assert stored is not None
    assert stored.full_name == "Jane Roe"
    assert stored.phone_number is None
    assert stored.password_hash == "hashed:Secret123"
    assert stored.roles == (UserRole.ADMIN,)
    assert result.roles == [UserRole.ADMIN]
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
                role=UserRole.USER,
            )
        )

    assert unit_of_work.commits == 0
    assert len(users.users) == 1

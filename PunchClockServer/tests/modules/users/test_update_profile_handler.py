import pytest

from punch_clock.modules.users.application.commands.update_profile_command import (
    UpdateProfileCommand,
)
from punch_clock.modules.users.application.handlers.update_profile_handler import (
    UpdateProfileHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    CurrentPasswordRequiredError,
    InvalidCurrentPasswordError,
)
from punch_clock.modules.users.domain.user import User
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeSessionRevoker,
    FakeUnitOfWork,
    InMemoryUserRepository,
    make_user,
)


def build_handler(
    user: User,
    unit_of_work: FakeUnitOfWork,
) -> tuple[UpdateProfileHandler, InMemoryUserRepository]:
    users = InMemoryUserRepository([user])
    return UpdateProfileHandler(
        users, FakePasswordHasher(), FakeSessionRevoker(), unit_of_work, FakeAuditLogger()
    ), users


def command(
    user: User,
    current_password: str | None = None,
    new_password: str | None = None,
) -> UpdateProfileCommand:
    return UpdateProfileCommand(
        user_id=user.id,
        full_name=" Johnny Doe ",
        phone_number="+55 81 98888-0000",
        current_password=current_password,
        new_password=new_password,
    )


async def test_update_profile_without_password_change() -> None:
    user = make_user(password="Secret123")
    unit_of_work = FakeUnitOfWork()
    handler, users = build_handler(user, unit_of_work)

    result = await handler.handle(command(user))

    stored = await users.get_by_id(user.id)
    assert stored is not None
    assert stored.full_name == "Johnny Doe"
    assert stored.phone_number == "+55 81 98888-0000"
    assert stored.password_hash == "hashed:Secret123"
    assert result.full_name == "Johnny Doe"
    assert unit_of_work.commits == 1


async def test_password_change_requires_current_password() -> None:
    user = make_user(password="Secret123")
    unit_of_work = FakeUnitOfWork()
    handler, users = build_handler(user, unit_of_work)

    with pytest.raises(CurrentPasswordRequiredError):
        await handler.handle(command(user, new_password="Another456"))

    stored = await users.get_by_id(user.id)
    assert stored is not None
    assert stored.password_hash == "hashed:Secret123"
    assert unit_of_work.commits == 0


async def test_password_change_fails_with_wrong_current_password() -> None:
    user = make_user(password="Secret123")
    unit_of_work = FakeUnitOfWork()
    handler, users = build_handler(user, unit_of_work)

    with pytest.raises(InvalidCurrentPasswordError):
        await handler.handle(command(user, current_password="Wrong123", new_password="Another456"))

    stored = await users.get_by_id(user.id)
    assert stored is not None
    assert stored.password_hash == "hashed:Secret123"
    assert unit_of_work.commits == 0


async def test_password_change_succeeds_with_valid_current_password() -> None:
    user = make_user(password="Secret123")
    unit_of_work = FakeUnitOfWork()
    handler, users = build_handler(user, unit_of_work)

    await handler.handle(command(user, current_password="Secret123", new_password="Another456"))

    stored = await users.get_by_id(user.id)
    assert stored is not None
    assert stored.password_hash == "hashed:Another456"
    assert unit_of_work.commits == 1

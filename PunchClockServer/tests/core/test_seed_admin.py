from punch_clock.core.config import Settings
from punch_clock.core.initializer import seed_admin
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import FakePasswordHasher, InMemoryUserRepository, make_user

ADMIN_EMAIL = "admin@punchclock.dev"


def settings(password: str | None) -> Settings:
    return Settings(
        _env_file=None,
        jwt_secret_key="a-private-signing-key-for-the-tests",
        seed_admin_email=ADMIN_EMAIL,
        seed_admin_password=password,
    )


async def test_admin_is_created_with_the_configured_password() -> None:
    users = InMemoryUserRepository()

    assert await seed_admin(users, FakePasswordHasher(), settings("Private123"))

    admin = await users.get_by_email(ADMIN_EMAIL)
    assert admin is not None
    assert admin.roles == (UserRole.ADMIN,)
    assert admin.password_hash == "hashed:Private123"


async def test_admin_is_not_created_without_a_password(caplog) -> None:
    users = InMemoryUserRepository()

    assert not await seed_admin(users, FakePasswordHasher(), settings(None))

    assert await users.get_by_email(ADMIN_EMAIL) is None
    assert "SEED_ADMIN_PASSWORD" in caplog.text


async def test_existing_admin_is_left_unchanged(caplog) -> None:
    existing = make_user(email=ADMIN_EMAIL)
    users = InMemoryUserRepository([existing])

    assert not await seed_admin(users, FakePasswordHasher(), settings("Private123"))

    assert await users.get_by_email(ADMIN_EMAIL) == existing
    assert caplog.text == ""

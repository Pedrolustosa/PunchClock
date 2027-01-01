from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from punch_clock.core.config import get_settings
from punch_clock.modules.auth.domain.exceptions import InvalidAccessTokenError
from punch_clock.modules.auth.infrastructure.jwt_token_service import ALGORITHM, JwtTokenService
from punch_clock.modules.users.application.commands.reject_registration_command import (
    RejectRegistrationCommand,
)
from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.commands.update_profile_command import (
    UpdateProfileCommand,
)
from punch_clock.modules.users.application.handlers.reject_employee_handler import (
    RejectEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.application.handlers.update_profile_handler import (
    UpdateProfileHandler,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.refresh_token_session_revoker import (
    RefreshTokenSessionRevoker,
)
from punch_clock.shared.team_access import Actor
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeSessionRevoker,
    FakeTokenService,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_refresh_token,
    make_user,
)

ADMIN = make_user(email="admin@punchclock.dev", roles=(UserRole.ADMIN,))
ANA = make_user(email="ana@punchclock.dev")


def tokens() -> JwtTokenService:
    return JwtTokenService(get_settings())


def raw_token(**claims: object) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(ANA.id),
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        **claims,
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), algorithm=ALGORITHM)


def test_access_token_carries_the_session_version() -> None:
    service = tokens()

    claims = service.decode_access_token(
        service.create_access_token(replace(ANA, session_version=3))
    )

    assert claims.user_id == ANA.id
    assert claims.session_version == 3


def test_token_without_session_version_counts_as_version_zero() -> None:
    assert tokens().decode_access_token(raw_token()).session_version == 0


@pytest.mark.parametrize("value", ["1", 1.5, None, True, [1]])
def test_malformed_session_version_is_rejected(value: object) -> None:
    with pytest.raises(InvalidAccessTokenError):
        tokens().decode_access_token(raw_token(sv=value))


async def test_deactivation_bumps_the_version_and_revokes_every_session() -> None:
    users = InMemoryUserRepository([ADMIN, ANA])
    sessions = FakeSessionRevoker()
    handler = SetEmployeeActiveHandler(users, sessions, FakeUnitOfWork(), FakeAuditLogger())

    await handler.handle(
        SetEmployeeActiveCommand(employee_id=ANA.id, is_active=False, actor_id=ADMIN.id)
    )
    await handler.handle(
        SetEmployeeActiveCommand(employee_id=ANA.id, is_active=True, actor_id=ADMIN.id)
    )

    assert (await users.get_by_id(ANA.id)).session_version == 1
    assert sessions.revoked == [ANA.id]


async def test_rejection_bumps_the_version_and_revokes_every_session() -> None:
    pending = make_user(
        email="new@punchclock.dev", is_active=False, registration_status=RegistrationStatus.PENDING
    )
    users = InMemoryUserRepository([pending])
    sessions = FakeSessionRevoker()
    handler = RejectEmployeeHandler(users, sessions, FakeUnitOfWork(), FakeAuditLogger())

    await handler.handle(
        RejectRegistrationCommand(
            employee_id=pending.id,
            actor=Actor(user_id=ADMIN.id, roles=frozenset({UserRole.ADMIN.value})),
        )
    )

    assert (await users.get_by_id(pending.id)).session_version == 1
    assert sessions.revoked == [pending.id]


def profile_command(new_password: str | None, refresh_token: str | None) -> UpdateProfileCommand:
    return UpdateProfileCommand(
        user_id=ANA.id,
        full_name=ANA.full_name,
        phone_number=None,
        current_password="Secret123" if new_password else None,
        new_password=new_password,
        refresh_token=refresh_token,
    )


async def test_own_password_change_keeps_the_current_session_only() -> None:
    users = InMemoryUserRepository([ANA])
    sessions = FakeSessionRevoker()
    handler = UpdateProfileHandler(
        users, FakePasswordHasher(), sessions, FakeUnitOfWork(), FakeAuditLogger()
    )

    await handler.handle(profile_command("Another456!", "current-refresh"))

    assert sessions.kept == [(ANA.id, "current-refresh")]
    assert sessions.revoked == []
    assert (await users.get_by_id(ANA.id)).session_version == 0


async def test_profile_change_without_password_keeps_every_session() -> None:
    users = InMemoryUserRepository([ANA])
    sessions = FakeSessionRevoker()
    handler = UpdateProfileHandler(
        users, FakePasswordHasher(), sessions, FakeUnitOfWork(), FakeAuditLogger()
    )

    await handler.handle(profile_command(None, "current-refresh"))

    assert sessions.kept == []
    assert sessions.revoked == []


def test_unknown_user_id_is_not_a_valid_subject() -> None:
    with pytest.raises(InvalidAccessTokenError):
        tokens().decode_access_token(raw_token(sub=str(uuid4())[:8]))


async def test_revoke_others_keeps_only_the_presented_refresh_token() -> None:
    service = FakeTokenService()
    refresh_tokens = InMemoryRefreshTokenRepository()
    current = make_refresh_token(ANA, "current")
    other = make_refresh_token(ANA, "other")
    foreign = make_refresh_token(ADMIN, "foreign")
    for token in (current, other, foreign):
        await refresh_tokens.add(token)
    revoker = RefreshTokenSessionRevoker(refresh_tokens, service, FixedClock(datetime.now(UTC)))

    await revoker.revoke_others(ANA.id, "current")

    assert refresh_tokens.tokens[current.id].revoked_at is None
    assert refresh_tokens.tokens[other.id].revoked_at is not None
    assert refresh_tokens.tokens[foreign.id].revoked_at is None


@pytest.mark.parametrize("presented", [None, "", "unknown", "foreign"])
async def test_revoke_others_revokes_everything_when_the_session_is_unknown(presented) -> None:
    service = FakeTokenService()
    refresh_tokens = InMemoryRefreshTokenRepository()
    current = make_refresh_token(ANA, "current")
    foreign = make_refresh_token(ADMIN, "foreign")
    for token in (current, foreign):
        await refresh_tokens.add(token)
    revoker = RefreshTokenSessionRevoker(refresh_tokens, service, FixedClock(datetime.now(UTC)))

    await revoker.revoke_others(ANA.id, presented)

    assert refresh_tokens.tokens[current.id].revoked_at is not None
    assert refresh_tokens.tokens[foreign.id].revoked_at is None

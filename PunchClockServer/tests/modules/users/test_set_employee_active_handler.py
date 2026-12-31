from datetime import UTC, datetime
from uuid import uuid4

import pytest

from punch_clock.modules.users.application.commands.set_employee_active_command import (
    SetEmployeeActiveCommand,
)
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.domain.exceptions import (
    CannotDeactivateSelfError,
    LastActiveAdminError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.refresh_token_session_revoker import (
    RefreshTokenSessionRevoker,
)
from tests.fakes import (
    FakeAuditLogger,
    FakeSessionRevoker,
    FakeTokenService,
    FakeUnitOfWork,
    FixedClock,
    InMemoryRefreshTokenRepository,
    InMemoryUserRepository,
    make_refresh_token,
    make_user,
)

ADMIN = make_user(email="admin@punchclock.dev", roles=(UserRole.ADMIN,), full_name="Admin")


def build(
    *existing: User,
) -> tuple[SetEmployeeActiveHandler, InMemoryUserRepository, FakeSessionRevoker, FakeUnitOfWork]:
    users = InMemoryUserRepository(list(existing))
    sessions = FakeSessionRevoker()
    unit_of_work = FakeUnitOfWork()
    return (
        SetEmployeeActiveHandler(users, sessions, unit_of_work, FakeAuditLogger()),
        users,
        sessions,
        unit_of_work,
    )


def command(target: User, is_active: bool, actor: User = ADMIN) -> SetEmployeeActiveCommand:
    return SetEmployeeActiveCommand(employee_id=target.id, actor_id=actor.id, is_active=is_active)


async def test_deactivate_revokes_sessions_and_commits_once() -> None:
    employee = make_user(email="ana@punchclock.dev")
    handler, users, sessions, unit_of_work = build(ADMIN, employee)

    result = await handler.handle(command(employee, is_active=False))

    stored = await users.get_by_id(employee.id)
    assert stored is not None
    assert stored.is_active is False
    assert result.is_active is False
    assert sessions.revoked == [employee.id]
    assert unit_of_work.commits == 1


async def test_activate_inactive_employee() -> None:
    employee = make_user(email="ana@punchclock.dev", is_active=False)
    handler, users, sessions, unit_of_work = build(ADMIN, employee)

    result = await handler.handle(command(employee, is_active=True))

    assert result.is_active is True
    assert sessions.revoked == []
    assert unit_of_work.commits == 1


@pytest.mark.parametrize("is_active", [True, False])
async def test_setting_current_state_is_idempotent(is_active: bool) -> None:
    employee = make_user(email="ana@punchclock.dev", is_active=is_active)
    handler, users, sessions, unit_of_work = build(ADMIN, employee)

    result = await handler.handle(command(employee, is_active=is_active))

    assert result.is_active is is_active
    assert sessions.revoked == []
    assert unit_of_work.commits == 0


async def test_admin_cannot_deactivate_self() -> None:
    other_admin = make_user(email="other@punchclock.dev", roles=(UserRole.ADMIN,))
    handler, users, sessions, unit_of_work = build(ADMIN, other_admin)

    with pytest.raises(CannotDeactivateSelfError):
        await handler.handle(command(ADMIN, is_active=False))

    stored = await users.get_by_id(ADMIN.id)
    assert stored is not None
    assert stored.is_active is True
    assert sessions.revoked == []
    assert unit_of_work.commits == 0


async def test_last_active_admin_cannot_be_deactivated() -> None:
    former_admin = make_user(
        email="former@punchclock.dev", roles=(UserRole.ADMIN,), is_active=False
    )
    handler, users, sessions, unit_of_work = build(ADMIN, former_admin)

    with pytest.raises(LastActiveAdminError):
        await handler.handle(command(ADMIN, is_active=False, actor=former_admin))

    assert sessions.revoked == []
    assert unit_of_work.commits == 0


async def test_admin_can_be_deactivated_when_another_admin_is_active() -> None:
    other_admin = make_user(email="other@punchclock.dev", roles=(UserRole.ADMIN,))
    handler, users, sessions, unit_of_work = build(ADMIN, other_admin)

    await handler.handle(command(other_admin, is_active=False))

    assert sessions.revoked == [other_admin.id]
    assert unit_of_work.commits == 1


async def test_unknown_employee_is_not_found() -> None:
    handler, _, _, unit_of_work = build(ADMIN)

    with pytest.raises(UserNotFoundError):
        await handler.handle(
            SetEmployeeActiveCommand(employee_id=uuid4(), actor_id=ADMIN.id, is_active=False)
        )

    assert unit_of_work.commits == 0


async def test_session_revoker_revokes_only_active_tokens_of_the_user() -> None:
    employee = make_user(email="ana@punchclock.dev")
    other = make_user(email="bia@punchclock.dev")
    active = make_refresh_token(employee, "active")
    already_revoked = make_refresh_token(employee, "old", revoked=True)
    others = make_refresh_token(other, "other")
    refresh_tokens = InMemoryRefreshTokenRepository()
    for token in (active, already_revoked, others):
        await refresh_tokens.add(token)
    now = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)

    await RefreshTokenSessionRevoker(
        refresh_tokens, FakeTokenService(), FixedClock(now)
    ).revoke_all(employee.id)

    assert refresh_tokens.tokens[active.id].revoked_at == now
    assert refresh_tokens.tokens[already_revoked.id].revoked_at != now
    assert refresh_tokens.tokens[already_revoked.id].revoked_at is not None
    assert refresh_tokens.tokens[others.id].revoked_at is None

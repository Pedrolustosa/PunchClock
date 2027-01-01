from datetime import UTC, datetime, timedelta
from uuid import UUID

from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.auth.application.sessions import issue_session
from punch_clock.modules.auth.domain.exceptions import InvalidRefreshTokenError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork

REUSE_GRACE = timedelta(seconds=30)


class RefreshTokenHandler:
    def __init__(
        self,
        users: UserRepository,
        tokens: TokenService,
        refresh_tokens: RefreshTokenRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._users = users
        self._tokens = tokens
        self._refresh_tokens = refresh_tokens
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: RefreshTokenCommand) -> AuthResponse:
        now = datetime.now(UTC)
        token_hash = self._tokens.hash_refresh_token(command.refresh_token)
        stored = await self._refresh_tokens.get_by_hash(token_hash)
        if stored is None:
            raise InvalidRefreshTokenError()
        if stored.revoked_at is not None:
            await self._handle_reuse(stored.user_id, stored.revoked_at, now)
            raise InvalidRefreshTokenError()
        if not stored.is_active(now):
            raise InvalidRefreshTokenError()

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise InvalidRefreshTokenError()

        if not await self._refresh_tokens.revoke(stored.id, now):
            raise InvalidRefreshTokenError()
        response = await issue_session(user, self._tokens, self._refresh_tokens)
        await self._unit_of_work.commit()
        return response

    async def _handle_reuse(self, user_id: UUID, revoked_at: datetime, now: datetime) -> None:
        if now - revoked_at <= REUSE_GRACE:
            return
        await self._refresh_tokens.revoke_all_for_user(user_id, now)
        await self._audit.record(
            AuditEvent.of(AuditAction.AUTH_REFRESH_REUSE_DETECTED, user_id, user_id, user_id)
        )
        await self._unit_of_work.commit()

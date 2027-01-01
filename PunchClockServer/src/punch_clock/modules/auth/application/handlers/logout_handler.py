from datetime import UTC, datetime

from punch_clock.modules.auth.application.commands.logout_command import LogoutCommand
from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class LogoutHandler:
    def __init__(
        self,
        tokens: TokenService,
        refresh_tokens: RefreshTokenRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._tokens = tokens
        self._refresh_tokens = refresh_tokens
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: LogoutCommand) -> None:
        now = datetime.now(UTC)
        token_hash = self._tokens.hash_refresh_token(command.refresh_token)
        stored = await self._refresh_tokens.get_by_hash(token_hash)
        if stored is None or not stored.is_active(now):
            return

        if await self._refresh_tokens.revoke(stored.id, now):
            await self._audit.record(
                AuditEvent.of(
                    AuditAction.AUTH_LOGGED_OUT, stored.user_id, stored.user_id, stored.user_id
                )
            )
            await self._unit_of_work.commit()

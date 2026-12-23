from datetime import UTC, datetime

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
from punch_clock.shared.unit_of_work import UnitOfWork


class RefreshTokenHandler:
    def __init__(
        self,
        users: UserRepository,
        tokens: TokenService,
        refresh_tokens: RefreshTokenRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._users = users
        self._tokens = tokens
        self._refresh_tokens = refresh_tokens
        self._unit_of_work = unit_of_work

    async def handle(self, command: RefreshTokenCommand) -> AuthResponse:
        now = datetime.now(UTC)
        token_hash = self._tokens.hash_refresh_token(command.refresh_token)
        stored = await self._refresh_tokens.get_by_hash(token_hash)
        if stored is None or not stored.is_active(now):
            raise InvalidRefreshTokenError()

        user = await self._users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise InvalidRefreshTokenError()

        await self._refresh_tokens.update(stored.revoke(now))
        response = await issue_session(user, self._tokens, self._refresh_tokens)
        await self._unit_of_work.commit()
        return response

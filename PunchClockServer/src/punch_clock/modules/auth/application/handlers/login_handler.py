from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.auth.application.sessions import issue_session
from punch_clock.modules.auth.domain.exceptions import InvalidCredentialsError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.unit_of_work import UnitOfWork


class LoginHandler:
    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        tokens: TokenService,
        refresh_tokens: RefreshTokenRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._tokens = tokens
        self._refresh_tokens = refresh_tokens
        self._unit_of_work = unit_of_work

    async def handle(self, command: LoginCommand) -> AuthResponse:
        user = await self._users.get_by_email(command.email.strip().lower())
        if user is None or not await self._hasher.verify(command.password, user.password_hash):
            raise InvalidCredentialsError()
        if not user.is_active:
            raise InvalidCredentialsError()

        response = await issue_session(user, self._tokens, self._refresh_tokens)
        await self._unit_of_work.commit()
        return response

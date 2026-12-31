from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.application.queries.authenticate_query import AuthenticateQuery
from punch_clock.modules.auth.domain.exceptions import InvalidAccessTokenError
from punch_clock.modules.users.application.ports.user_repository import UserRepository


class AuthenticateHandler:
    def __init__(self, users: UserRepository, tokens: TokenService) -> None:
        self._users = users
        self._tokens = tokens

    async def handle(self, query: AuthenticateQuery) -> AuthenticatedUser:
        claims = self._tokens.decode_access_token(query.access_token)
        user = await self._users.get_for_session(claims.user_id)
        if user is None or not user.is_active or user.session_version != claims.session_version:
            raise InvalidAccessTokenError()
        return AuthenticatedUser(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=tuple(role.value for role in user.roles),
        )

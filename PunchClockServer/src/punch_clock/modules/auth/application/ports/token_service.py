from typing import Protocol

from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.auth.application.dtos.issued_refresh_token import IssuedRefreshToken
from punch_clock.modules.users.domain.user import User


class TokenService(Protocol):
    def create_access_token(self, user: User) -> str: ...

    def decode_access_token(self, token: str) -> AuthenticatedUser: ...

    def issue_refresh_token(self) -> IssuedRefreshToken: ...

    def hash_refresh_token(self, token: str) -> str: ...

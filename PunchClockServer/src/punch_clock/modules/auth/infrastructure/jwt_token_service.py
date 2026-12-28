import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from punch_clock.core.config import Settings
from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.auth.application.dtos.issued_refresh_token import IssuedRefreshToken
from punch_clock.modules.auth.domain.exceptions import InvalidAccessTokenError
from punch_clock.modules.users.domain.user import User

ALGORITHM = "HS256"


class JwtTokenService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._signing_key = settings.jwt_secret_key.get_secret_value()

    def create_access_token(self, user: User) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": str(user.id),
            "email": user.email,
            "name": user.full_name,
            "jti": uuid4().hex,
            "iat": now,
            "exp": now + timedelta(minutes=self._settings.access_token_expire_minutes),
            "iss": self._settings.jwt_issuer,
            "aud": self._settings.jwt_audience,
            "role": [role.value for role in user.roles],
        }
        return jwt.encode(payload, self._signing_key, algorithm=ALGORITHM)

    def decode_access_token(self, token: str) -> AuthenticatedUser:
        try:
            payload = jwt.decode(
                token,
                self._signing_key,
                algorithms=[ALGORITHM],
                issuer=self._settings.jwt_issuer,
                audience=self._settings.jwt_audience,
                options={"require": ["exp", "sub", "iss", "aud"]},
            )
            user_id = UUID(payload["sub"])
        except (jwt.PyJWTError, ValueError) as error:
            raise InvalidAccessTokenError() from error

        roles = payload.get("role", [])
        if isinstance(roles, str):
            roles = [roles]
        return AuthenticatedUser(
            user_id=user_id,
            email=payload.get("email", ""),
            full_name=payload.get("name", ""),
            roles=tuple(roles),
        )

    def issue_refresh_token(self) -> IssuedRefreshToken:
        token = secrets.token_urlsafe(48)
        return IssuedRefreshToken(
            token=token,
            token_hash=self.hash_refresh_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=self._settings.refresh_token_expire_days),
        )

    def hash_refresh_token(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

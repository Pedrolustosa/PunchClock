from datetime import UTC, datetime
from uuid import uuid4

from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.auth.domain.refresh_token import RefreshToken
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.domain.user import User


async def issue_session(
    user: User,
    tokens: TokenService,
    refresh_tokens: RefreshTokenRepository,
) -> AuthResponse:
    issued = tokens.issue_refresh_token()
    await refresh_tokens.add(
        RefreshToken(
            id=uuid4(),
            user_id=user.id,
            token_hash=issued.token_hash,
            expires_at=issued.expires_at,
            created_at=datetime.now(UTC),
        )
    )
    return AuthResponse(
        access_token=tokens.create_access_token(user),
        refresh_token=issued.token,
        user=to_user_dto(user),
    )

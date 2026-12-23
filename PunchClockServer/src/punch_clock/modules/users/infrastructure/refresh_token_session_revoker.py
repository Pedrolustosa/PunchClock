from uuid import UUID

from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.shared.clock import Clock


class RefreshTokenSessionRevoker:
    def __init__(self, refresh_tokens: RefreshTokenRepository, clock: Clock) -> None:
        self._refresh_tokens = refresh_tokens
        self._clock = clock

    async def revoke_all(self, user_id: UUID) -> None:
        await self._refresh_tokens.revoke_all_for_user(user_id, self._clock.now())

from uuid import UUID

from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.shared.clock import Clock


class RefreshTokenSessionRevoker:
    def __init__(
        self, refresh_tokens: RefreshTokenRepository, tokens: TokenService, clock: Clock
    ) -> None:
        self._refresh_tokens = refresh_tokens
        self._tokens = tokens
        self._clock = clock

    async def revoke_all(self, user_id: UUID) -> None:
        await self._refresh_tokens.revoke_all_for_user(user_id, self._clock.now())

    async def revoke_others(self, user_id: UUID, current_refresh_token: str | None) -> None:
        now = self._clock.now()
        keep = None
        if current_refresh_token:
            stored = await self._refresh_tokens.get_by_hash(
                self._tokens.hash_refresh_token(current_refresh_token)
            )
            if stored is not None and stored.user_id == user_id and stored.is_active(now):
                keep = stored.id
        await self._refresh_tokens.revoke_all_for_user(user_id, now, keep)

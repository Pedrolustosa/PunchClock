from datetime import datetime
from typing import Protocol
from uuid import UUID

from punch_clock.modules.auth.domain.refresh_token import RefreshToken


class RefreshTokenRepository(Protocol):
    async def add(self, token: RefreshToken) -> None: ...

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None: ...

    async def revoke(self, token_id: UUID, revoked_at: datetime) -> bool: ...

    async def revoke_all_for_user(
        self, user_id: UUID, revoked_at: datetime, keep: UUID | None = None
    ) -> None: ...

    async def count_inactive_before(self, cutoff: datetime) -> int: ...

    async def delete_inactive_before(self, cutoff: datetime) -> int: ...

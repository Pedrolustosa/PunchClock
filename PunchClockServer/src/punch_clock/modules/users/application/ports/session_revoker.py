from typing import Protocol
from uuid import UUID


class SessionRevoker(Protocol):
    async def revoke_all(self, user_id: UUID) -> None: ...

    async def revoke_others(self, user_id: UUID, current_refresh_token: str | None) -> None: ...

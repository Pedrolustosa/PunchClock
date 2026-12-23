from typing import Protocol
from uuid import UUID


class SessionRevoker(Protocol):
    async def revoke_all(self, user_id: UUID) -> None: ...

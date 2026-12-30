from datetime import datetime
from typing import Protocol
from uuid import UUID


class AcknowledgementRepository(Protocol):
    async def get_version(self, user_id: UUID) -> int | None: ...

    async def upsert(self, user_id: UUID, version: int, at: datetime) -> None: ...

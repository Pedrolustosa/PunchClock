from datetime import datetime
from typing import Protocol

from punch_clock.modules.audit.domain.audit_log import AuditLog


class AuditLogRepository(Protocol):
    async def add(self, log: AuditLog) -> None: ...

    async def search(
        self,
        date_from: datetime | None,
        date_to: datetime | None,
        entity_type: str | None,
        action: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]: ...

    async def count_before(self, cutoff: datetime) -> int: ...

    async def delete_before(self, cutoff: datetime) -> int: ...

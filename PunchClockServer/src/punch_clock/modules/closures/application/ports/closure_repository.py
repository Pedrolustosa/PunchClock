from collections.abc import Collection, Sequence
from typing import Protocol
from uuid import UUID

from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.month_snapshot import MonthSnapshot


class ClosureRepository(Protocol):
    async def add(self, closure: MonthClosure, snapshots: Sequence[MonthSnapshot]) -> None: ...

    async def get_by_month(self, month: str) -> MonthClosure | None: ...

    async def list_all(self) -> list[MonthClosure]: ...

    async def list_snapshots(self, closure_id: UUID) -> list[MonthSnapshot]: ...

    async def delete(self, closure: MonthClosure) -> None: ...

    async def count_snapshots(self, closure_ids: Collection[UUID]) -> dict[UUID, int]: ...

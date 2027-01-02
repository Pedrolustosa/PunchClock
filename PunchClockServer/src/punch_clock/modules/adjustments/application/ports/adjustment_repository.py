from collections.abc import Collection
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.punches.application.day_validation import PunchType


class AdjustmentRepository(Protocol):
    async def add(self, request: AdjustmentRequest) -> None: ...

    async def update(self, request: AdjustmentRequest) -> None: ...

    async def get_by_id(self, adjustment_id: UUID) -> AdjustmentRequest | None: ...

    async def get_by_id_for_user(
        self, adjustment_id: UUID, user_id: UUID
    ) -> AdjustmentRequest | None: ...

    async def list_ids_for_user(self, user_id: UUID) -> list[UUID]: ...

    async def exists_pending(
        self,
        user_id: UUID,
        kind: AdjustmentKind,
        work_date: date,
        punch_type: PunchType | None,
        punch_id: UUID | None,
    ) -> bool: ...

    async def claim_pending(
        self,
        adjustment_id: UUID,
        decided_by: UUID,
        decided_at: datetime,
        status: AdjustmentStatus,
        note: str | None,
    ) -> bool: ...

    async def search_by_user(
        self,
        user_id: UUID,
        status: AdjustmentStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AdjustmentRequest], int]: ...

    async def search_all(
        self,
        status: AdjustmentStatus | None,
        search: str | None,
        page: int,
        page_size: int,
        user_ids: Collection[UUID] | None = None,
    ) -> tuple[list[AdjustmentRequest], int]: ...

    async def count_pending(self, user_ids: Collection[UUID] | None = None) -> int: ...

    async def count_pending_in_period(self, start: date, end: date) -> int: ...

from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.punches.application.day_validation import PunchType


class AdjustmentRepository(Protocol):
    async def add(self, request: AdjustmentRequest) -> None: ...

    async def update(self, request: AdjustmentRequest) -> None: ...

    async def get_by_id_for_user(
        self, adjustment_id: UUID, user_id: UUID
    ) -> AdjustmentRequest | None: ...

    async def exists_pending(
        self,
        user_id: UUID,
        kind: AdjustmentKind,
        work_date: date,
        punch_type: PunchType | None,
        punch_id: UUID | None,
    ) -> bool: ...

    async def search_by_user(
        self,
        user_id: UUID,
        status: AdjustmentStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AdjustmentRequest], int]: ...

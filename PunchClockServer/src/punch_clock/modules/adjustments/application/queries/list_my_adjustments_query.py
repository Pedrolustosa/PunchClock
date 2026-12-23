from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus


@dataclass(frozen=True, slots=True)
class ListMyAdjustmentsQuery:
    user_id: UUID
    status: AdjustmentStatus | None
    page: int
    page_size: int

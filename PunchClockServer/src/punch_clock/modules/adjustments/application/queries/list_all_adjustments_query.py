from dataclasses import dataclass

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus


@dataclass(frozen=True, slots=True)
class ListAllAdjustmentsQuery:
    status: AdjustmentStatus | None
    search: str | None
    page: int
    page_size: int

from pydantic import Field

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.shared.schemas import CamelModel


class ListAdjustmentsParams(CamelModel):
    status: AdjustmentStatus | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)

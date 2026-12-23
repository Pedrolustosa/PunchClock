from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.shared.schemas import CamelModel


class PagedAdjustmentsResponse(CamelModel):
    items: list[AdjustmentDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int

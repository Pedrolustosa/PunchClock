from punch_clock.modules.adjustments.application.dtos.admin_adjustment_dto import (
    AdminAdjustmentDto,
)
from punch_clock.shared.schemas import CamelModel


class PagedAdminAdjustmentsResponse(CamelModel):
    items: list[AdminAdjustmentDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int

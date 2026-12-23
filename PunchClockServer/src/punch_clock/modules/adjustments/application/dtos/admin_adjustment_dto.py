from uuid import UUID

from punch_clock.modules.adjustments.application.dtos.adjustment_dto import AdjustmentDto
from punch_clock.shared.schemas import CamelModel


class AdjustmentEmployeeDto(CamelModel):
    id: UUID
    full_name: str
    email: str


class AdminAdjustmentDto(AdjustmentDto):
    employee: AdjustmentEmployeeDto

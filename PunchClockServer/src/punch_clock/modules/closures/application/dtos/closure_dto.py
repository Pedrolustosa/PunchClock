from datetime import datetime
from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class ClosureDto(CamelModel):
    month: str
    closed_at: datetime
    closed_by: UUID
    closed_by_name: str
    employee_count: int

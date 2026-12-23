from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ApproveAdjustmentCommand:
    adjustment_id: UUID
    admin_id: UUID
    note: str | None

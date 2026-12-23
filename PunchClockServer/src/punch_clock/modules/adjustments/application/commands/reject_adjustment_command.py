from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RejectAdjustmentCommand:
    adjustment_id: UUID
    admin_id: UUID
    note: str

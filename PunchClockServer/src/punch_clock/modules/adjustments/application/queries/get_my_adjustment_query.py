from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetMyAdjustmentQuery:
    user_id: UUID
    adjustment_id: UUID

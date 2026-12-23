from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetAdjustmentDetailQuery:
    adjustment_id: UUID

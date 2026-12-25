from dataclasses import dataclass, field
from uuid import UUID

from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class GetAdjustmentDetailQuery:
    adjustment_id: UUID
    actor: Actor = field(kw_only=True)

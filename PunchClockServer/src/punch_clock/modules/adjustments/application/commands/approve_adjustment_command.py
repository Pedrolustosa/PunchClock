from dataclasses import dataclass
from uuid import UUID

from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ApproveAdjustmentCommand:
    adjustment_id: UUID
    actor: Actor
    note: str | None

from dataclasses import dataclass
from uuid import UUID

from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class RejectAdjustmentCommand:
    adjustment_id: UUID
    actor: Actor
    note: str

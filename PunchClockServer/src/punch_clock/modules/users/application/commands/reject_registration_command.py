from dataclasses import dataclass, field
from uuid import UUID

from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class RejectRegistrationCommand:
    employee_id: UUID
    reason: str | None = None
    actor: Actor = field(kw_only=True)

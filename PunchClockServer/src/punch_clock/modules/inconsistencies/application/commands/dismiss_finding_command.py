from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class DismissFindingCommand:
    actor: Actor
    user_id: UUID
    work_date: date
    code: InconsistencyCode
    note: str | None = None

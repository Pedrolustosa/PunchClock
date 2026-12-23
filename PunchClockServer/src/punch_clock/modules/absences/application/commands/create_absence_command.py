from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


@dataclass(frozen=True, slots=True)
class CreateAbsenceCommand:
    user_id: UUID
    kind: AbsenceKind
    start_date: date
    end_date: date
    note: str | None
    actor_id: UUID

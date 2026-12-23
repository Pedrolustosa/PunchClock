from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeleteAbsenceCommand:
    absence_id: UUID

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ImportNationalHolidaysCommand:
    year: int
    actor_id: UUID

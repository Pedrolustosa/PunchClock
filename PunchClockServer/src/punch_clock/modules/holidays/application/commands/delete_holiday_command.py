from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeleteHolidayCommand:
    holiday_id: UUID
    actor_id: UUID | None = None

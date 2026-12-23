from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetMyTimesheetQuery:
    user_id: UUID
    month: str | None

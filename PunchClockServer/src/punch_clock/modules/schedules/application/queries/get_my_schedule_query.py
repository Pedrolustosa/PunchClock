from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetMyScheduleQuery:
    user_id: UUID

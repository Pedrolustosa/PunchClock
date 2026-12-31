from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetScheduleHistoryQuery:
    user_id: UUID

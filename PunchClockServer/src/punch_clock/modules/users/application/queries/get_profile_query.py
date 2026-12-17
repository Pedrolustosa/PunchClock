from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GetProfileQuery:
    user_id: UUID

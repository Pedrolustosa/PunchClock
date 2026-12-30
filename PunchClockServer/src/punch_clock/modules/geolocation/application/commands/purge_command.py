from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PurgeCommand:
    actor_id: UUID
    older_than_days: int

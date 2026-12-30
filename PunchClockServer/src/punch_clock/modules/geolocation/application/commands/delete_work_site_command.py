from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeleteWorkSiteCommand:
    actor_id: UUID
    site_id: UUID

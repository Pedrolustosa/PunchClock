from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class UpdateWorkSiteCommand:
    actor_id: UUID
    site_id: UUID
    name: str
    latitude: float
    longitude: float
    radius_meters: int
    is_active: bool

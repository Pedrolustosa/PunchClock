from dataclasses import dataclass
from datetime import date
from uuid import UUID

from punch_clock.shared.geolocation import LocationStatus
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ListPunchLocationsQuery:
    actor: Actor
    date_from: date | None = None
    date_to: date | None = None
    user_id: UUID | None = None
    status: LocationStatus | None = None
    page: int = 1
    page_size: int = 50

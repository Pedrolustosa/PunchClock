from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from punch_clock.shared.geolocation import LocationStatus


@dataclass(frozen=True, slots=True)
class PunchLocation:
    punch_id: UUID
    user_id: UUID
    work_date: date
    status: LocationStatus
    site_id: UUID | None = None
    site_name: str | None = None
    distance_meters: int | None = None
    accuracy_meters: int | None = None
    latitude: float | None = None
    longitude: float | None = None


@dataclass(frozen=True, slots=True)
class PunchLocationRecord:
    location: PunchLocation
    punch_type: str
    punched_at: datetime

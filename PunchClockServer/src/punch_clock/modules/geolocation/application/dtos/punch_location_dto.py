from datetime import date, datetime
from uuid import UUID

from punch_clock.shared.geolocation import LocationStatus
from punch_clock.shared.schemas import CamelModel


class PunchLocationDto(CamelModel):
    punch_id: UUID
    user_id: UUID
    employee_name: str
    work_date: date
    punched_at: datetime
    local_time: str
    punch_type: str
    status: LocationStatus
    site_name: str | None
    distance_meters: int | None
    accuracy_meters: int | None
    latitude: float | None
    longitude: float | None

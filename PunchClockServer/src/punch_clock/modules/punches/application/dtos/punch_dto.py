from datetime import date, datetime
from uuid import UUID

from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.geolocation import LocationStatus
from punch_clock.shared.schemas import CamelModel


class PunchDto(CamelModel):
    id: UUID
    type: PunchType
    punched_at: datetime
    work_date: date
    origin: PunchOrigin = PunchOrigin.CLOCK
    location_status: LocationStatus = LocationStatus.NOT_COLLECTED
    location_site_name: str | None = None

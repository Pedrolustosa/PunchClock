from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class WorkSiteDto(CamelModel):
    id: UUID
    name: str
    latitude: float
    longitude: float
    radius_meters: int
    is_active: bool

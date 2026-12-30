from typing import Annotated

from pydantic import Field, StringConstraints

from punch_clock.modules.geolocation.domain.work_site import (
    MAX_NAME_LENGTH,
    MAX_RADIUS_METERS,
    MIN_RADIUS_METERS,
)
from punch_clock.shared.schemas import CamelModel

SiteName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_NAME_LENGTH)
]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Radius = Annotated[int, Field(ge=MIN_RADIUS_METERS, le=MAX_RADIUS_METERS, strict=True)]


class CreateWorkSiteRequest(CamelModel):
    name: SiteName
    latitude: Latitude
    longitude: Longitude
    radius_meters: Radius
    is_active: bool = True

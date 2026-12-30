from punch_clock.modules.geolocation.application.requests.create_work_site_request import (
    Latitude,
    Longitude,
    Radius,
    SiteName,
)
from punch_clock.shared.schemas import CamelModel


class UpdateWorkSiteRequest(CamelModel):
    name: SiteName
    latitude: Latitude
    longitude: Longitude
    radius_meters: Radius
    is_active: bool

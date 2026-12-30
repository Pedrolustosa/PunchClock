from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.shared.schemas import CamelModel


class GeolocationSettingsDto(CamelModel):
    mode: GeolocationMode
    notice_version: int
    acknowledged: bool
    max_accuracy_meters: int

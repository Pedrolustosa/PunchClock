from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.shared.schemas import CamelModel


class ChangeModeRequest(CamelModel):
    mode: GeolocationMode

from typing import Protocol

from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode


class GeolocationSettingsRepository(Protocol):
    async def get_mode(self) -> GeolocationMode: ...

    async def set_mode(self, mode: GeolocationMode) -> None: ...

from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.infrastructure.models import GeolocationSettingsModel

SETTINGS_ID = 1


class SqlAlchemyGeolocationSettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_mode(self) -> GeolocationMode:
        model = await self._session.get(GeolocationSettingsModel, SETTINGS_ID)
        if model is None:
            return GeolocationMode.OFF
        try:
            return GeolocationMode(model.mode)
        except ValueError:
            return GeolocationMode.OFF

    async def set_mode(self, mode: GeolocationMode) -> None:
        model = await self._session.get(GeolocationSettingsModel, SETTINGS_ID)
        if model is None:
            self._session.add(GeolocationSettingsModel(id=SETTINGS_ID, mode=mode.value))
        else:
            model.mode = mode.value
        await self._session.flush()

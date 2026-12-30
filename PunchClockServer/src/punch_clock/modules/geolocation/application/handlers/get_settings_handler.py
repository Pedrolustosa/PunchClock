from uuid import UUID

from punch_clock.modules.geolocation.application.dtos.geolocation_settings_dto import (
    GeolocationSettingsDto,
)
from punch_clock.modules.geolocation.application.ports.acknowledgement_repository import (
    AcknowledgementRepository,
)
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.queries.get_settings_query import (
    GetSettingsQuery,
)
from punch_clock.modules.geolocation.domain.evaluator import MAX_ACCURACY_METERS
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.notice import NOTICE_VERSION


async def build_settings_dto(
    settings: GeolocationSettingsRepository,
    acknowledgements: AcknowledgementRepository,
    user_id: UUID,
    mode: GeolocationMode | None = None,
) -> GeolocationSettingsDto:
    current = mode if mode is not None else await settings.get_mode()
    version = await acknowledgements.get_version(user_id)
    return GeolocationSettingsDto(
        mode=current,
        notice_version=NOTICE_VERSION,
        acknowledged=version == NOTICE_VERSION,
        max_accuracy_meters=MAX_ACCURACY_METERS,
    )


class GetSettingsHandler:
    def __init__(
        self,
        settings: GeolocationSettingsRepository,
        acknowledgements: AcknowledgementRepository,
    ) -> None:
        self._settings = settings
        self._acknowledgements = acknowledgements

    async def handle(self, query: GetSettingsQuery) -> GeolocationSettingsDto:
        return await build_settings_dto(self._settings, self._acknowledgements, query.user_id)

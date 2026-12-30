from collections.abc import Collection
from datetime import date
from uuid import UUID

from punch_clock.modules.geolocation.application.ports.acknowledgement_repository import (
    AcknowledgementRepository,
)
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.ports.punch_location_repository import (
    PunchLocationRepository,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.domain.evaluator import evaluate_location, round_coordinate
from punch_clock.modules.geolocation.domain.exceptions import (
    LocationLowAccuracyError,
    LocationNoticeRequiredError,
    LocationOutsideSiteError,
    LocationRequiredError,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.notice import NOTICE_VERSION
from punch_clock.modules.geolocation.domain.punch_location import PunchLocation
from punch_clock.shared.geolocation import (
    NOT_COLLECTED,
    LocationInput,
    LocationOutcome,
    LocationStatus,
    LocationSummary,
)


def rounded(location: LocationInput) -> LocationInput:
    return LocationInput(
        latitude=round_coordinate(location.latitude),
        longitude=round_coordinate(location.longitude),
        accuracy_meters=location.accuracy_meters,
    )


class PunchLocationPolicyService:
    def __init__(
        self,
        settings: GeolocationSettingsRepository,
        sites: WorkSiteRepository,
        acknowledgements: AcknowledgementRepository,
        locations: PunchLocationRepository,
    ) -> None:
        self._settings = settings
        self._sites = sites
        self._acknowledgements = acknowledgements
        self._locations = locations

    async def evaluate(self, user_id: UUID, location: LocationInput | None) -> LocationOutcome:
        mode = await self._settings.get_mode()
        if mode == GeolocationMode.OFF:
            return NOT_COLLECTED
        acknowledged = await self._acknowledgements.get_version(user_id) == NOTICE_VERSION
        if mode == GeolocationMode.RECORD:
            if location is None or not acknowledged:
                return NOT_COLLECTED
            return evaluate_location(rounded(location), await self._sites.list_active())
        if not acknowledged:
            raise LocationNoticeRequiredError()
        if location is None:
            raise LocationRequiredError()
        outcome = evaluate_location(rounded(location), await self._sites.list_active())
        if outcome.status == LocationStatus.LOW_ACCURACY:
            raise LocationLowAccuracyError()
        if outcome.status == LocationStatus.OUTSIDE:
            raise LocationOutsideSiteError()
        return outcome

    async def attach(
        self, punch_id: UUID, user_id: UUID, work_date: date, outcome: LocationOutcome
    ) -> None:
        if outcome.status == LocationStatus.NOT_COLLECTED:
            return
        await self._locations.add(
            PunchLocation(
                punch_id=punch_id,
                user_id=user_id,
                work_date=work_date,
                status=outcome.status,
                site_id=outcome.site_id,
                site_name=outcome.site_name,
                distance_meters=outcome.distance_meters,
                accuracy_meters=outcome.accuracy_meters,
                latitude=None if outcome.latitude is None else round_coordinate(outcome.latitude),
                longitude=(
                    None if outcome.longitude is None else round_coordinate(outcome.longitude)
                ),
            )
        )

    async def get_for_punches(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]:
        if not punch_ids:
            return {}
        return await self._locations.get_summaries(punch_ids)

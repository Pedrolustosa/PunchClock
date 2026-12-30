from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from punch_clock.modules.geolocation.application.services.punch_location_policy_service import (
    PunchLocationPolicyService,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.notice import NOTICE_VERSION
from punch_clock.modules.geolocation.domain.punch_location import PunchLocation
from punch_clock.modules.geolocation.domain.work_site import WorkSite
from punch_clock.shared.geolocation import LocationInput, LocationStatus
from tests.fakes import (
    FakeAuditLogger,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAcknowledgementRepository,
    InMemoryPunchLocationRepository,
    InMemoryPunchRepository,
    InMemorySettingsRepository,
    InMemoryWorkSiteRepository,
)

NOW = datetime(2026, 12, 29, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 29)
MATRIZ_LAT = -8.04761
MATRIZ_LON = -34.877
METERS_PER_DEGREE = 111_195


def make_site(
    name: str = "Matriz",
    latitude: float = MATRIZ_LAT,
    longitude: float = MATRIZ_LON,
    radius: int = 100,
    active: bool = True,
) -> WorkSite:
    return WorkSite(
        id=uuid4(),
        name=name,
        latitude=latitude,
        longitude=longitude,
        radius_meters=radius,
        is_active=active,
    )


def north_of(meters: float, accuracy: float = 10) -> LocationInput:
    return LocationInput(
        latitude=MATRIZ_LAT + meters / METERS_PER_DEGREE,
        longitude=MATRIZ_LON,
        accuracy_meters=accuracy,
    )


def make_location(
    user_id: UUID,
    work_date: date,
    status: LocationStatus = LocationStatus.INSIDE,
    punch_id: UUID | None = None,
    latitude: float | None = MATRIZ_LAT,
) -> PunchLocation:
    return PunchLocation(
        punch_id=punch_id or uuid4(),
        user_id=user_id,
        work_date=work_date,
        status=status,
        site_id=uuid4(),
        site_name="Matriz",
        distance_meters=30,
        accuracy_meters=None if latitude is None else 12,
        latitude=latitude,
        longitude=None if latitude is None else MATRIZ_LON,
    )


@dataclass
class GeoWorld:
    sites: InMemoryWorkSiteRepository
    settings: InMemorySettingsRepository
    acknowledgements: InMemoryAcknowledgementRepository
    locations: InMemoryPunchLocationRepository
    punches: InMemoryPunchRepository
    audit: FakeAuditLogger
    unit_of_work: FakeUnitOfWork
    clock: FixedClock
    policy: PunchLocationPolicyService


def make_geo_world(
    mode: GeolocationMode | None = None,
    sites: list[WorkSite] | None = None,
    acknowledged: tuple[UUID, ...] = (),
    old_version: tuple[UUID, ...] = (),
) -> GeoWorld:
    punches = InMemoryPunchRepository()
    site_repo = InMemoryWorkSiteRepository(sites)
    settings = InMemorySettingsRepository(mode)
    versions = {user_id: (NOTICE_VERSION, NOW) for user_id in acknowledged}
    versions.update({user_id: (NOTICE_VERSION - 1, NOW) for user_id in old_version})
    acknowledgements = InMemoryAcknowledgementRepository(versions)
    locations = InMemoryPunchLocationRepository(punches=punches)
    return GeoWorld(
        sites=site_repo,
        settings=settings,
        acknowledgements=acknowledgements,
        locations=locations,
        punches=punches,
        audit=FakeAuditLogger(),
        unit_of_work=FakeUnitOfWork(site_repo, settings, acknowledgements, locations, punches),
        clock=FixedClock(NOW),
        policy=PunchLocationPolicyService(settings, site_repo, acknowledgements, locations),
    )

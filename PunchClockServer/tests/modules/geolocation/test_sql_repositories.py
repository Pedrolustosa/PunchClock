from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, time
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import punch_clock.main  # noqa: F401
from punch_clock.core.database import Base
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.infrastructure.acknowledgement_repository import (
    SqlAlchemyAcknowledgementRepository,
)
from punch_clock.modules.geolocation.infrastructure.geolocation_settings_repository import (
    SqlAlchemyGeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.infrastructure.punch_location_repository import (
    SqlAlchemyPunchLocationRepository,
)
from punch_clock.modules.geolocation.infrastructure.reader import SqlAlchemyPunchLocationReader
from punch_clock.modules.geolocation.infrastructure.work_site_repository import (
    SqlAlchemyWorkSiteRepository,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository
from punch_clock.modules.roles.infrastructure.models import RoleModel
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.geolocation import LocationStatus, LocationSummary
from tests.fakes import make_user
from tests.modules.geolocation.helpers import make_location, make_site
from tests.modules.timesheets.helpers import RECIFE

ANA = make_user(email="ana@punchclock.dev")


@asynccontextmanager
async def database() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        for role in UserRole:
            session.add(RoleModel(id=uuid4(), name=role.value))
        await session.flush()
        await SqlAlchemyUserRepository(session).add(ANA)
        await session.commit()
        yield session
    await engine.dispose()


async def add_punch(
    session: AsyncSession,
    day: date,
    hour: int,
    status=LocationStatus.INSIDE,
    kind=PunchType.ENTRY,
):
    at = datetime.combine(day, time(hour), tzinfo=RECIFE).astimezone(UTC)
    punch = Punch(id=uuid4(), user_id=ANA.id, type=kind, punched_at=at, work_date=day)
    await SqlAlchemyPunchRepository(session).add(punch)
    location = make_location(ANA.id, day, status, punch_id=punch.id)
    await SqlAlchemyPunchLocationRepository(session).add(location)
    return punch, location


async def test_search_orders_by_punched_at_and_purge_keeps_status() -> None:
    async with database() as session:
        repository = SqlAlchemyPunchLocationRepository(session)
        _, old = await add_punch(session, date(2026, 10, 1), 8, LocationStatus.OUTSIDE)
        _, recent = await add_punch(session, date(2026, 12, 28), 8)
        await add_punch(session, date(2026, 12, 28), 9, kind=PunchType.LUNCH_START)
        await session.commit()

        records, total = await repository.search(
            [ANA.id], date(2026, 9, 1), date(2026, 12, 31), None, 1, 2
        )
        purged = await repository.purge_coordinates(date(2026, 11, 1))
        again = await repository.purge_coordinates(date(2026, 11, 1))
        await session.commit()
        session.expire_all()
        outside, _ = await repository.search(
            [ANA.id], date(2026, 9, 1), date(2026, 12, 31), LocationStatus.OUTSIDE, 1, 10
        )

        assert total == 3
        assert [record.punched_at.hour for record in records] == [12, 11]
        assert records[1].location == recent
        assert records[0].punch_type == "LunchStart"
        assert (purged, again) == (1, 0)
        [record] = outside
        assert (record.location.latitude, record.location.longitude) == (None, None)
        assert record.location.accuracy_meters is None
        assert (record.location.status, record.location.site_name) == (
            LocationStatus.OUTSIDE,
            old.site_name,
        )
        assert record.location.distance_meters == old.distance_meters


async def test_reader_returns_summaries_in_one_batch() -> None:
    async with database() as session:
        punch, _ = await add_punch(session, date(2026, 12, 28), 8)
        await session.commit()

        summaries = await SqlAlchemyPunchLocationReader(session).get_for_punches(
            [punch.id, uuid4()]
        )

        assert summaries == {punch.id: LocationSummary(LocationStatus.INSIDE, "Matriz")}
        assert await SqlAlchemyPunchLocationReader(session).get_for_punches([]) == {}


async def test_sites_settings_and_acknowledgements_round_trip() -> None:
    async with database() as session:
        sites = SqlAlchemyWorkSiteRepository(session)
        settings = SqlAlchemyGeolocationSettingsRepository(session)
        acknowledgements = SqlAlchemyAcknowledgementRepository(session)
        site = make_site("Matriz Recife")
        await sites.add(site)
        await sites.add(make_site("Filial", active=False))
        at = datetime(2026, 12, 29, 15, tzinfo=UTC)
        await acknowledgements.upsert(ANA.id, 1, at)
        await acknowledgements.upsert(ANA.id, 2, at)
        default_mode = await settings.get_mode()
        await settings.set_mode(GeolocationMode.ENFORCE)
        await session.commit()

        assert default_mode == GeolocationMode.OFF
        assert await settings.get_mode() == GeolocationMode.ENFORCE
        assert await sites.exists_name("matriz recife")
        assert not await sites.exists_name("matriz recife", except_id=site.id)
        assert (await sites.count(), await sites.count_active()) == (2, 1)
        assert await sites.get(site.id) == site
        assert await acknowledgements.get_version(ANA.id) == 2

        await sites.delete(site)
        assert await sites.get(site.id) is None

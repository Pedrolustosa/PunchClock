from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.geolocation.application.commands.purge_command import PurgeCommand
from punch_clock.modules.geolocation.application.handlers.purge_handler import PurgeHandler
from punch_clock.modules.geolocation.application.requests.purge_request import PurgeRequest
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.geolocation import LocationStatus
from tests.fakes import FixedClock
from tests.modules.geolocation.helpers import make_geo_world, make_location
from tests.modules.timesheets.helpers import RECIFE

ADMIN = uuid4()
ANA = uuid4()


def purge(world, days, clock=None):
    return PurgeHandler(
        world.locations, clock or world.clock, RECIFE, world.unit_of_work, world.audit
    ).handle(PurgeCommand(actor_id=ADMIN, older_than_days=days))


async def test_purges_only_older_coordinates_and_keeps_the_rest() -> None:
    world = make_geo_world()
    old = make_location(ANA, date(2026, 11, 28), LocationStatus.OUTSIDE)
    limit = make_location(ANA, date(2026, 11, 29))
    recent = make_location(ANA, date(2026, 12, 20))
    for location in (old, limit, recent):
        await world.locations.add(location)

    result = await purge(world, 30)

    assert result.count == 1
    purged = world.locations.locations[old.punch_id]
    assert (purged.latitude, purged.longitude, purged.accuracy_meters) == (None, None, None)
    assert (purged.status, purged.site_name, purged.distance_meters) == (
        LocationStatus.OUTSIDE,
        "Matriz",
        30,
    )
    assert world.locations.locations[limit.punch_id].latitude is not None
    assert world.locations.locations[recent.punch_id].latitude is not None
    [event] = world.audit.events
    assert event.action == AuditAction.GEOLOCATION_PURGED
    assert event.details == {"olderThanDays": 30, "count": 1}
    assert world.unit_of_work.commits == 1


async def test_is_idempotent() -> None:
    world = make_geo_world()
    await world.locations.add(make_location(ANA, date(2026, 1, 5)))
    await world.locations.add(make_location(ANA, date(2026, 1, 6), latitude=None))

    first = await purge(world, 30)
    second = await purge(world, 30)

    assert (first.count, second.count) == (1, 0)
    assert len(world.audit.events) == 2


async def test_limit_uses_the_work_time_zone() -> None:
    world = make_geo_world()
    location = make_location(ANA, date(2026, 11, 29))
    await world.locations.add(location)
    late_night_utc = FixedClock(datetime(2026, 12, 30, 2, 0, tzinfo=UTC))

    result = await purge(world, 30, late_night_utc)

    assert result.count == 0


@pytest.mark.parametrize(("days", "valid"), [(29, False), (30, True), (3650, True), (3651, False)])
def test_older_than_days_limits(days, valid) -> None:
    if valid:
        assert PurgeRequest.model_validate({"olderThanDays": days}).older_than_days == days
    else:
        with pytest.raises(ValidationError):
            PurgeRequest.model_validate({"olderThanDays": days})

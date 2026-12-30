from dataclasses import replace
from datetime import UTC, date, datetime, time
from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.geolocation.application.handlers.list_punch_locations_handler import (
    ListPunchLocationsHandler,
)
from punch_clock.modules.geolocation.application.queries.list_punch_locations_query import (
    ListPunchLocationsQuery,
)
from punch_clock.modules.geolocation.application.requests.list_punch_locations_params import (
    ListPunchLocationsParams,
)
from punch_clock.modules.geolocation.domain.exceptions import InvalidLocationPeriodError
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.domain.exceptions import ReportTooLargeError
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.geolocation import LocationStatus
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import FakeTeamAccess, InMemoryUserRepository, actor_of, make_user
from tests.modules.geolocation.helpers import make_geo_world, make_location
from tests.modules.timesheets.helpers import RECIFE

ADMIN = make_user(email="admin@punchclock.dev", full_name="Admin", roles=(UserRole.ADMIN,))
GESTORA = make_user(
    email="gestora@punchclock.dev",
    full_name="Gestora A",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
ANA = make_user(email="ana@punchclock.dev", full_name="Ana Lima", manager_id=GESTORA.id)
BETO = make_user(email="beto@punchclock.dev", full_name="Beto Reis")


async def scenario(extra_users=()):
    world = make_geo_world()
    users = InMemoryUserRepository([ADMIN, GESTORA, ANA, BETO, *extra_users])

    async def punch(user, day, hour, kind=PunchType.ENTRY, status=LocationStatus.OUTSIDE, lat=-8.0):
        at = datetime.combine(day, time(hour), tzinfo=RECIFE).astimezone(UTC)
        record = Punch(id=uuid4(), user_id=user.id, type=kind, punched_at=at, work_date=day)
        await world.punches.add(record)
        location = make_location(user.id, day, status, punch_id=record.id, latitude=lat)
        await world.locations.add(location)
        return record

    await punch(ANA, date(2026, 12, 28), 8)
    await punch(ANA, date(2026, 12, 28), 12, PunchType.LUNCH_START, LocationStatus.INSIDE)
    await punch(BETO, date(2026, 12, 27), 9, status=LocationStatus.LOW_ACCURACY, lat=None)
    await punch(ANA, date(2026, 12, 10), 8)
    handler = ListPunchLocationsHandler(
        world.locations, users, FakeTeamAccess(users), world.clock, RECIFE
    )
    return world, handler


async def run(handler, actor, **filters):
    return await handler.handle(ListPunchLocationsQuery(actor=actor_of(actor), **filters))


async def test_admin_sees_everyone_newest_first_with_coordinates() -> None:
    _, handler = await scenario()

    result = await run(handler, ADMIN)

    assert (result.date_from, result.date_to) == (date(2026, 12, 23), date(2026, 12, 29))
    assert [(item.employee_name, item.local_time, item.punch_type) for item in result.items] == [
        ("Ana Lima", "12:00", "LunchStart"),
        ("Ana Lima", "08:00", "Entry"),
        ("Beto Reis", "09:00", "Entry"),
    ]
    assert result.items[0].latitude == -8.0
    assert (result.items[0].site_name, result.items[0].distance_meters) == ("Matriz", 30)


async def test_manager_sees_only_direct_team() -> None:
    _, handler = await scenario()

    result = await run(handler, GESTORA)

    assert {item.employee_name for item in result.items} == {"Ana Lima"}


async def test_manager_asking_for_outsider_is_forbidden() -> None:
    _, handler = await scenario()

    with pytest.raises(NotInTeamError):
        await run(handler, GESTORA, user_id=BETO.id)


async def test_filters_and_pagination() -> None:
    _, handler = await scenario()

    by_status = await run(handler, ADMIN, status=LocationStatus.INSIDE)
    by_user = await run(handler, ADMIN, user_id=BETO.id)
    by_period = await run(handler, ADMIN, date_from=date(2026, 12, 1), date_to=date(2026, 12, 31))
    page = await run(handler, ADMIN, page=2, page_size=2)

    assert [item.punch_type for item in by_status.items] == ["LunchStart"]
    assert [item.employee_name for item in by_user.items] == ["Beto Reis"]
    assert len(by_period.items) == 4
    assert (len(page.items), page.total_items, page.total_pages) == (1, 3, 2)


async def test_purged_coordinates_are_null() -> None:
    _, handler = await scenario()

    result = await run(handler, ADMIN, user_id=BETO.id)

    item = result.items[0]
    assert (item.latitude, item.longitude, item.accuracy_meters) == (None, None, None)
    assert item.status == LocationStatus.LOW_ACCURACY


async def test_limit_of_500_employees() -> None:
    extra = [make_user(email=f"u{index}@punchclock.dev") for index in range(500)]
    _, handler = await scenario(extra)

    with pytest.raises(ReportTooLargeError):
        await run(handler, ADMIN)


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-12-10", "to": "2026-12-01"},
        {"from": "2026-11-01", "to": "2026-12-05"},
        {"status": "NotCollected"},
        {"page": 0},
        {"pageSize": 101},
    ],
)
def test_invalid_params_are_unprocessable(params) -> None:
    with pytest.raises(ValidationError):
        ListPunchLocationsParams.model_validate(params)


async def test_computed_period_over_31_days_is_unprocessable() -> None:
    _, handler = await scenario()

    with pytest.raises(InvalidLocationPeriodError):
        await run(handler, ADMIN, date_from=date(2026, 12, 30), date_to=date(2026, 12, 1))


async def test_inactive_employee_is_still_listed() -> None:
    _, handler = await scenario()
    users = handler._users
    await users.update(replace(ANA, is_active=False))

    result = await run(handler, ADMIN, user_id=ANA.id)

    assert len(result.items) == 2

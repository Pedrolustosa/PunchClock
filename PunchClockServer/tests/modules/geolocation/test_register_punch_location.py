from datetime import timedelta

import pytest

from punch_clock.modules.geolocation.domain.exceptions import LocationOutsideSiteError
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.punches.application.commands.register_punch_command import (
    RegisterPunchCommand,
)
from punch_clock.modules.punches.application.handlers.get_today_punches_handler import (
    GetTodayPunchesHandler,
)
from punch_clock.modules.punches.application.handlers.register_punch_handler import (
    RegisterPunchHandler,
)
from punch_clock.modules.punches.application.queries.get_today_punches_query import (
    GetTodayPunchesQuery,
)
from punch_clock.modules.punches.application.requests.register_punch_request import (
    RegisterPunchRequest,
)
from punch_clock.modules.punches.domain.exceptions import (
    InactiveUserPunchError,
    InvalidPunchSequenceError,
)
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.geolocation import LocationOutcome, LocationStatus
from tests.fakes import (
    FakePunchLocationPolicy,
    FakeUnitOfWork,
    FixedClock,
    InMemoryPunchLocationRepository,
    InMemoryPunchRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.geolocation.helpers import NOW, make_geo_world, make_site, north_of
from tests.modules.timesheets.helpers import RECIFE

ANA = make_user(email="ana@punchclock.dev")
INSIDE = LocationOutcome(
    status=LocationStatus.INSIDE,
    site_name="Matriz",
    distance_meters=30,
    accuracy_meters=10,
    latitude=-8.0,
    longitude=-34.0,
)


def handler(policy, punches=None, users=None, unit_of_work=None) -> RegisterPunchHandler:
    punches = punches or InMemoryPunchRepository()
    return RegisterPunchHandler(
        InMemoryUserRepository(users or [ANA]),
        punches,
        FixedClock(NOW),
        RECIFE,
        unit_of_work or FakeUnitOfWork(punches),
        policy,
    )


async def test_without_location_the_flow_is_unchanged() -> None:
    policy = FakePunchLocationPolicy()
    punches = InMemoryPunchRepository()
    unit_of_work = FakeUnitOfWork(punches)

    result = await handler(policy, punches, unit_of_work=unit_of_work).handle(
        RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY)
    )

    assert result.location_status == LocationStatus.NOT_COLLECTED
    assert result.location_site_name is None
    assert len(punches.punches) == 1
    assert unit_of_work.commits == 1
    assert policy.attached == []


async def test_location_is_stored_in_the_same_unit_of_work_with_one_commit() -> None:
    punches = InMemoryPunchRepository()
    locations = InMemoryPunchLocationRepository(punches=punches)
    policy = FakePunchLocationPolicy(INSIDE, locations=locations)
    unit_of_work = FakeUnitOfWork(punches, locations)

    result = await handler(policy, punches, unit_of_work=unit_of_work).handle(
        RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY, location=north_of(30))
    )

    assert unit_of_work.commits == 1
    assert (result.location_status, result.location_site_name) == (LocationStatus.INSIDE, "Matriz")
    [stored] = locations.locations.values()
    assert stored.punch_id == result.id
    assert stored.work_date == result.work_date
    assert policy.evaluations == [(ANA.id, north_of(30))]


async def test_policy_error_creates_no_punch() -> None:
    punches = InMemoryPunchRepository()
    unit_of_work = FakeUnitOfWork(punches)
    policy = FakePunchLocationPolicy(error=LocationOutsideSiteError())

    with pytest.raises(LocationOutsideSiteError):
        await handler(policy, punches, unit_of_work=unit_of_work).handle(
            RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY, location=north_of(5000))
        )

    assert punches.punches == {}
    assert unit_of_work.commits == 0


async def test_existing_validations_run_before_the_policy() -> None:
    inactive = make_user(email="ivo@punchclock.dev", is_active=False)
    policy = FakePunchLocationPolicy(error=LocationOutsideSiteError())

    with pytest.raises(InactiveUserPunchError):
        await handler(policy, users=[inactive]).handle(
            RegisterPunchCommand(user_id=inactive.id, type=PunchType.ENTRY, location=north_of(1))
        )
    with pytest.raises(InvalidPunchSequenceError):
        await handler(policy).handle(
            RegisterPunchCommand(user_id=ANA.id, type=PunchType.EXIT, location=north_of(1))
        )

    assert policy.evaluations == []


@pytest.mark.parametrize("mode", [GeolocationMode.OFF, GeolocationMode.RECORD])
async def test_off_and_record_follow_the_current_flow(mode) -> None:
    world = make_geo_world(mode, [make_site()], acknowledged=(ANA.id,))
    unit_of_work = FakeUnitOfWork(world.punches, world.locations)

    result = await handler(world.policy, world.punches, unit_of_work=unit_of_work).handle(
        RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY, location=north_of(5000))
    )

    off = mode == GeolocationMode.OFF
    expected = LocationStatus.NOT_COLLECTED if off else LocationStatus.OUTSIDE
    assert result.location_status == expected
    assert len(world.punches.punches) == 1
    assert len(world.locations.locations) == (0 if off else 1)
    assert unit_of_work.commits == 1


async def test_enforce_refusal_with_real_policy_creates_nothing() -> None:
    world = make_geo_world(GeolocationMode.ENFORCE, [make_site()], acknowledged=(ANA.id,))
    unit_of_work = FakeUnitOfWork(world.punches, world.locations)

    with pytest.raises(LocationOutsideSiteError):
        await handler(world.policy, world.punches, unit_of_work=unit_of_work).handle(
            RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY, location=north_of(5000))
        )

    assert world.punches.punches == {}
    assert world.locations.locations == {}
    assert unit_of_work.commits == 0


def test_request_location_is_optional_and_validated() -> None:
    assert RegisterPunchRequest.model_validate({"type": "Entry"}).location is None
    accepted = RegisterPunchRequest.model_validate(
        {"type": "Entry", "location": {"latitude": -8.1, "longitude": -34.9, "accuracyMeters": 0}}
    )
    assert accepted.location is not None
    for invalid in (
        {"latitude": 95, "longitude": 0, "accuracyMeters": 5},
        {"latitude": 0, "longitude": -181, "accuracyMeters": 5},
        {"latitude": 0, "longitude": 0, "accuracyMeters": -1},
        {"latitude": 0, "longitude": 0, "accuracyMeters": 100_001},
    ):
        with pytest.raises(ValueError):
            RegisterPunchRequest.model_validate({"type": "Entry", "location": invalid})


async def test_today_punches_are_filled_in_one_batch() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], acknowledged=(ANA.id,))
    unit_of_work = FakeUnitOfWork(world.punches, world.locations)
    register = handler(world.policy, world.punches, unit_of_work=unit_of_work)
    await register.handle(
        RegisterPunchCommand(user_id=ANA.id, type=PunchType.ENTRY, location=north_of(10))
    )
    later = RegisterPunchHandler(
        InMemoryUserRepository([ANA]),
        world.punches,
        FixedClock(NOW + timedelta(hours=3)),
        RECIFE,
        unit_of_work,
        world.policy,
    )
    await later.handle(RegisterPunchCommand(user_id=ANA.id, type=PunchType.LUNCH_START))

    today = await GetTodayPunchesHandler(
        world.punches, FixedClock(NOW + timedelta(hours=4)), RECIFE, world.locations
    ).handle(GetTodayPunchesQuery(user_id=ANA.id))

    assert [(p.location_status, p.location_site_name) for p in today.punches] == [
        (LocationStatus.INSIDE, "Matriz"),
        (LocationStatus.NOT_COLLECTED, None),
    ]
    assert len(world.locations.summary_queries) == 1

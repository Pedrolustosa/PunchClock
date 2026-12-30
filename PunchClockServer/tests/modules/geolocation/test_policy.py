from datetime import date
from uuid import uuid4

import pytest

from punch_clock.modules.geolocation.domain.exceptions import (
    LocationLowAccuracyError,
    LocationNoticeRequiredError,
    LocationOutsideSiteError,
    LocationRequiredError,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.shared.exceptions import BusinessRuleError
from punch_clock.shared.geolocation import (
    NOT_COLLECTED,
    LocationInput,
    LocationOutcome,
    LocationStatus,
)
from tests.modules.geolocation.helpers import (
    MATRIZ_LAT,
    MATRIZ_LON,
    make_geo_world,
    make_site,
    north_of,
)

ANA = uuid4()
DAY = date(2026, 12, 29)


async def test_off_ignores_location_even_with_acknowledgement() -> None:
    world = make_geo_world(GeolocationMode.OFF, [make_site()], acknowledged=(ANA,))

    outcome = await world.policy.evaluate(ANA, north_of(10))
    await world.policy.attach(uuid4(), ANA, DAY, outcome)

    assert outcome == NOT_COLLECTED
    assert world.locations.locations == {}


async def test_without_settings_row_behaves_as_off() -> None:
    world = make_geo_world(None, [make_site()], acknowledged=(ANA,))

    assert await world.policy.evaluate(ANA, north_of(10)) == NOT_COLLECTED


@pytest.mark.parametrize(
    ("location", "status"),
    [
        (north_of(30), LocationStatus.INSIDE),
        (north_of(5000), LocationStatus.OUTSIDE),
        (north_of(0, accuracy=500), LocationStatus.LOW_ACCURACY),
    ],
)
async def test_record_with_acknowledgement_never_refuses(location, status) -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], acknowledged=(ANA,))
    punch_id = uuid4()

    outcome = await world.policy.evaluate(ANA, location)
    await world.policy.attach(punch_id, ANA, DAY, outcome)

    assert outcome.status == status
    assert world.locations.locations[punch_id].status == status
    assert world.locations.locations[punch_id].work_date == DAY


async def test_record_without_location_is_not_collected() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], acknowledged=(ANA,))

    assert await world.policy.evaluate(ANA, None) == NOT_COLLECTED


async def test_record_without_acknowledgement_discards_location() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()])

    outcome = await world.policy.evaluate(ANA, north_of(10))
    await world.policy.attach(uuid4(), ANA, DAY, outcome)

    assert outcome == NOT_COLLECTED
    assert world.locations.locations == {}


async def test_old_notice_version_counts_as_not_acknowledged() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], old_version=(ANA,))

    assert await world.policy.evaluate(ANA, north_of(10)) == NOT_COLLECTED


async def test_enforce_inside_is_accepted() -> None:
    world = make_geo_world(GeolocationMode.ENFORCE, [make_site()], acknowledged=(ANA,))

    outcome = await world.policy.evaluate(ANA, north_of(30))

    assert outcome.status == LocationStatus.INSIDE


@pytest.mark.parametrize(
    ("acknowledged", "location", "error"),
    [
        (True, north_of(5000), LocationOutsideSiteError),
        (True, north_of(0, accuracy=500), LocationLowAccuracyError),
        (True, None, LocationRequiredError),
        (False, north_of(10), LocationNoticeRequiredError),
        (False, None, LocationNoticeRequiredError),
    ],
)
async def test_enforce_refusals_raise_specific_errors_and_store_nothing(
    acknowledged, location, error
) -> None:
    world = make_geo_world(
        GeolocationMode.ENFORCE, [make_site()], acknowledged=(ANA,) if acknowledged else ()
    )

    with pytest.raises(error) as raised:
        await world.policy.evaluate(ANA, location)

    assert isinstance(raised.value, BusinessRuleError)
    assert world.locations.locations == {}


async def test_enforce_without_active_site_is_outside() -> None:
    world = make_geo_world(GeolocationMode.ENFORCE, [make_site(active=False)], acknowledged=(ANA,))

    with pytest.raises(LocationOutsideSiteError):
        await world.policy.evaluate(ANA, north_of(0))


async def test_attach_does_nothing_for_not_collected() -> None:
    world = make_geo_world(GeolocationMode.RECORD)

    await world.policy.attach(uuid4(), ANA, DAY, NOT_COLLECTED)

    assert world.locations.locations == {}


async def test_coordinates_are_rounded_before_evaluating_and_storing() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], acknowledged=(ANA,))
    raw = LocationInput(latitude=-8.047612345, longitude=-34.877004999, accuracy_meters=12.4)
    punch_id = uuid4()

    outcome = await world.policy.evaluate(ANA, raw)
    await world.policy.attach(punch_id, ANA, DAY, outcome)

    stored = world.locations.locations[punch_id]
    assert (stored.latitude, stored.longitude) == (-8.04761, -34.877)
    assert stored.accuracy_meters == 12
    assert stored.distance_meters == 0


async def test_attach_rounds_coordinates_of_any_outcome() -> None:
    world = make_geo_world(GeolocationMode.RECORD)
    outcome = LocationOutcome(
        status=LocationStatus.OUTSIDE, latitude=MATRIZ_LAT + 0.0000049, longitude=MATRIZ_LON
    )
    punch_id = uuid4()

    await world.policy.attach(punch_id, ANA, DAY, outcome)

    assert world.locations.locations[punch_id].latitude == MATRIZ_LAT


async def test_reader_returns_summaries_only_for_stored_punches() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site()], acknowledged=(ANA,))
    stored, missing = uuid4(), uuid4()
    await world.policy.attach(stored, ANA, DAY, await world.policy.evaluate(ANA, north_of(10)))

    summaries = await world.policy.get_for_punches([stored, missing])

    assert set(summaries) == {stored}
    assert summaries[stored].status == LocationStatus.INSIDE
    assert summaries[stored].site_name == "Matriz"
    assert await world.policy.get_for_punches([]) == {}

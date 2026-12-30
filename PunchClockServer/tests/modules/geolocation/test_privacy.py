from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.geolocation.application.commands.change_mode_command import (
    ChangeModeCommand,
)
from punch_clock.modules.geolocation.application.commands.create_work_site_command import (
    CreateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.commands.purge_command import PurgeCommand
from punch_clock.modules.geolocation.application.handlers.change_mode_handler import (
    ChangeModeHandler,
)
from punch_clock.modules.geolocation.application.handlers.create_work_site_handler import (
    CreateWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.handlers.purge_handler import PurgeHandler
from punch_clock.modules.geolocation.domain.exceptions import (
    LocationLowAccuracyError,
    LocationNoticeRequiredError,
    LocationOutsideSiteError,
    LocationRequiredError,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.punches.application.requests.location_request import LocationRequest
from tests.modules.geolocation.helpers import (
    MATRIZ_LAT,
    MATRIZ_LON,
    make_geo_world,
    make_location,
    north_of,
)
from tests.modules.timesheets.helpers import RECIFE

ADMIN = uuid4()
COORDINATE_TEXTS = ("-8.04", "8.047", "-34.87", "34.877")


def contains_coordinates(text: str) -> bool:
    return any(fragment in text for fragment in COORDINATE_TEXTS)


async def test_audit_events_never_contain_coordinates() -> None:
    world = make_geo_world(GeolocationMode.RECORD)
    await CreateWorkSiteHandler(world.sites, world.unit_of_work, world.audit).handle(
        CreateWorkSiteCommand(ADMIN, "Matriz", MATRIZ_LAT, MATRIZ_LON, 100)
    )
    await ChangeModeHandler(
        world.settings, world.sites, world.acknowledgements, world.unit_of_work, world.audit
    ).handle(ChangeModeCommand(actor_id=ADMIN, mode=GeolocationMode.ENFORCE))
    await world.locations.add(make_location(uuid4(), world.clock.now().date().replace(year=2025)))
    await PurgeHandler(
        world.locations, world.clock, RECIFE, world.unit_of_work, world.audit
    ).handle(PurgeCommand(actor_id=ADMIN, older_than_days=30))

    assert len(world.audit.events) == 3
    for event in world.audit.events:
        text = repr(event)
        assert not contains_coordinates(text), text
        assert "latitude" not in text.lower() and "longitude" not in text.lower()


@pytest.mark.parametrize(
    ("acknowledged", "location", "error"),
    [
        (True, north_of(5000), LocationOutsideSiteError),
        (True, north_of(0, accuracy=500), LocationLowAccuracyError),
        (True, None, LocationRequiredError),
        (False, north_of(10), LocationNoticeRequiredError),
    ],
)
async def test_refusal_errors_never_contain_coordinates(acknowledged, location, error) -> None:
    user_id = uuid4()
    world = make_geo_world(GeolocationMode.ENFORCE, acknowledged=(user_id,) if acknowledged else ())

    with pytest.raises(error) as raised:
        await world.policy.evaluate(user_id, location)

    text = f"{raised.value} {raised.value.message} {raised.value.field} {raised.value!r}"
    assert not contains_coordinates(text), text
    assert raised.value.field == error.__name__.removesuffix("Error")


def test_refusal_messages_are_distinct() -> None:
    errors = [
        LocationRequiredError(),
        LocationNoticeRequiredError(),
        LocationLowAccuracyError(),
        LocationOutsideSiteError(),
    ]

    assert len({error.message for error in errors}) == 4
    assert len({error.field for error in errors}) == 4


@pytest.mark.parametrize(
    "payload",
    [
        {"latitude": 91.123456, "longitude": -34.877123, "accuracyMeters": 10},
        {"latitude": -8.047123, "longitude": 181.654321, "accuracyMeters": 10},
        {"latitude": -8.047123, "longitude": -34.877123, "accuracyMeters": 100001},
    ],
)
def test_invalid_location_messages_do_not_echo_values(payload) -> None:
    with pytest.raises(ValidationError) as raised:
        LocationRequest.model_validate(payload)

    messages = " ".join(str(error["msg"]) for error in raised.value.errors())
    assert not any(fragment in messages for fragment in ("123", "654", "100001"))

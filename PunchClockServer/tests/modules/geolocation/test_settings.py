from datetime import timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.geolocation.application.commands.acknowledge_notice_command import (
    AcknowledgeNoticeCommand,
)
from punch_clock.modules.geolocation.application.commands.change_mode_command import (
    ChangeModeCommand,
)
from punch_clock.modules.geolocation.application.handlers.acknowledge_notice_handler import (
    AcknowledgeNoticeHandler,
)
from punch_clock.modules.geolocation.application.handlers.change_mode_handler import (
    ChangeModeHandler,
)
from punch_clock.modules.geolocation.application.handlers.get_settings_handler import (
    GetSettingsHandler,
)
from punch_clock.modules.geolocation.application.queries.get_settings_query import (
    GetSettingsQuery,
)
from punch_clock.modules.geolocation.application.requests.change_mode_request import (
    ChangeModeRequest,
)
from punch_clock.modules.geolocation.domain.exceptions import NoActiveSiteError
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.notice import NOTICE_VERSION
from punch_clock.shared.audit import AuditAction
from tests.fakes import FixedClock
from tests.modules.geolocation.helpers import NOW, make_geo_world, make_site

ADMIN = uuid4()
ANA = uuid4()


def change(world, mode):
    return ChangeModeHandler(
        world.settings, world.sites, world.acknowledgements, world.unit_of_work, world.audit
    ).handle(ChangeModeCommand(actor_id=ADMIN, mode=mode))


def settings_of(world, user_id):
    return GetSettingsHandler(world.settings, world.acknowledgements).handle(
        GetSettingsQuery(user_id=user_id)
    )


def acknowledge(world, user_id, clock=None):
    return AcknowledgeNoticeHandler(
        world.acknowledgements, clock or world.clock, world.unit_of_work, world.audit
    ).handle(AcknowledgeNoticeCommand(user_id=user_id))


async def test_default_mode_is_off_without_row() -> None:
    result = await settings_of(make_geo_world(None), ANA)

    assert result.mode == GeolocationMode.OFF
    assert (result.notice_version, result.acknowledged, result.max_accuracy_meters) == (
        NOTICE_VERSION,
        False,
        100,
    )


async def test_enforce_requires_an_active_site() -> None:
    world = make_geo_world(GeolocationMode.RECORD, [make_site(active=False)])

    with pytest.raises(NoActiveSiteError):
        await change(world, GeolocationMode.ENFORCE)

    assert world.settings.mode == GeolocationMode.RECORD
    assert world.audit.events == []


@pytest.mark.parametrize(
    ("previous", "mode"),
    [
        (None, GeolocationMode.RECORD),
        (GeolocationMode.RECORD, GeolocationMode.ENFORCE),
        (GeolocationMode.ENFORCE, GeolocationMode.OFF),
        (GeolocationMode.RECORD, GeolocationMode.RECORD),
    ],
)
async def test_changing_mode_audits_previous_and_new(previous, mode) -> None:
    world = make_geo_world(previous, [make_site()])

    result = await change(world, mode)

    assert result.mode == mode
    assert world.settings.mode == mode
    assert world.unit_of_work.commits == 1
    [event] = world.audit.events
    assert event.action == AuditAction.GEOLOCATION_MODE_CHANGED
    assert event.details == {"previousMode": previous or GeolocationMode.OFF, "mode": mode}


def test_unknown_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ChangeModeRequest.model_validate({"mode": "Always"})


async def test_first_acknowledgement_is_stored_and_audited() -> None:
    world = make_geo_world(GeolocationMode.RECORD)

    await acknowledge(world, ANA)

    assert world.acknowledgements.versions[ANA] == (NOTICE_VERSION, NOW)
    assert (await settings_of(world, ANA)).acknowledged
    [event] = world.audit.events
    assert event.action == AuditAction.GEOLOCATION_NOTICE_ACKNOWLEDGED
    assert event.details == {"version": NOTICE_VERSION}
    assert (event.actor_id, event.subject_user_id) == (ANA, ANA)
    assert world.unit_of_work.commits == 1


async def test_repeating_keeps_the_date_and_does_not_audit_again() -> None:
    world = make_geo_world(GeolocationMode.RECORD)
    await acknowledge(world, ANA)

    await acknowledge(world, ANA, FixedClock(NOW + timedelta(days=3)))

    assert world.acknowledgements.versions[ANA] == (NOTICE_VERSION, NOW)
    assert len(world.audit.events) == 1
    assert world.unit_of_work.commits == 1


async def test_old_version_is_not_acknowledged_and_can_be_renewed() -> None:
    world = make_geo_world(GeolocationMode.RECORD, old_version=(ANA,))

    assert not (await settings_of(world, ANA)).acknowledged
    await acknowledge(world, ANA)

    assert (await settings_of(world, ANA)).acknowledged
    assert len(world.audit.events) == 1

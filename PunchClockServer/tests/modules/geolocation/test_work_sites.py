from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.geolocation.application.commands.create_work_site_command import (
    CreateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.commands.delete_work_site_command import (
    DeleteWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.commands.update_work_site_command import (
    UpdateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.handlers.create_work_site_handler import (
    CreateWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.handlers.delete_work_site_handler import (
    DeleteWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.handlers.list_work_sites_handler import (
    ListWorkSitesHandler,
)
from punch_clock.modules.geolocation.application.handlers.update_work_site_handler import (
    UpdateWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.queries.list_work_sites_query import (
    ListWorkSitesQuery,
)
from punch_clock.modules.geolocation.application.requests.create_work_site_request import (
    CreateWorkSiteRequest,
)
from punch_clock.modules.geolocation.domain.exceptions import (
    NoActiveSiteError,
    TooManyWorkSitesError,
    WorkSiteNameConflictError,
    WorkSiteNotFoundError,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.shared.audit import AuditAction
from tests.modules.geolocation.helpers import make_geo_world, make_location, make_site

ADMIN = uuid4()


def create(world, name="Matriz", radius=100, active=True):
    return CreateWorkSiteHandler(world.sites, world.unit_of_work, world.audit).handle(
        CreateWorkSiteCommand(ADMIN, name, -8.04761, -34.877, radius, active)
    )


def update(world, site, **changes):
    values = {
        "name": site.name,
        "latitude": site.latitude,
        "longitude": site.longitude,
        "radius_meters": site.radius_meters,
        "is_active": site.is_active,
        **changes,
    }
    return UpdateWorkSiteHandler(
        world.sites, world.settings, world.unit_of_work, world.audit
    ).handle(UpdateWorkSiteCommand(actor_id=ADMIN, site_id=site.id, **values))


def delete(world, site_id):
    return DeleteWorkSiteHandler(
        world.sites, world.settings, world.unit_of_work, world.audit
    ).handle(DeleteWorkSiteCommand(actor_id=ADMIN, site_id=site_id))


async def test_create_update_delete_with_audit_and_one_commit_each() -> None:
    world = make_geo_world()

    created = await create(world)
    site = await world.sites.get(created.id)
    updated = await update(world, site, name="Matriz Recife", radius_meters=150)
    await delete(world, created.id)

    assert (updated.name, updated.radius_meters) == ("Matriz Recife", 150)
    assert world.sites.sites == {}
    assert world.unit_of_work.commits == 3
    assert [event.action for event in world.audit.events] == [
        AuditAction.WORK_SITE_CREATED,
        AuditAction.WORK_SITE_UPDATED,
        AuditAction.WORK_SITE_DELETED,
    ]
    assert world.audit.events[1].details == {
        "name": "Matriz Recife",
        "radiusMeters": 150,
        "isActive": True,
    }
    assert world.audit.events[0].entity_type == "WorkSite"


async def test_list_is_sorted_by_name() -> None:
    world = make_geo_world(sites=[make_site("Zeta"), make_site("alfa"), make_site("Beta")])

    result = await ListWorkSitesHandler(world.sites).handle(ListWorkSitesQuery())

    assert [site.name for site in result] == ["alfa", "Beta", "Zeta"]


@pytest.mark.parametrize("name", ["matriz", "  MATRIZ ", "Matriz"])
async def test_duplicate_name_ignoring_case_is_conflict(name) -> None:
    world = make_geo_world(sites=[make_site("Matriz")])

    with pytest.raises(WorkSiteNameConflictError):
        await create(world, name=name.strip())

    assert world.audit.events == []


async def test_renaming_to_another_sites_name_is_conflict_but_keeping_own_name_is_fine() -> None:
    matriz, filial = make_site("Matriz"), make_site("Filial")
    world = make_geo_world(sites=[matriz, filial])

    with pytest.raises(WorkSiteNameConflictError):
        await update(world, filial, name="MATRIZ")
    await update(world, matriz, name="matriz", radius_meters=200)

    assert world.sites.sites[matriz.id].name == "matriz"


async def test_fifty_first_site_is_rejected() -> None:
    world = make_geo_world(sites=[make_site(f"Local {index}") for index in range(50)])

    with pytest.raises(TooManyWorkSitesError):
        await create(world, name="Mais um")


async def test_missing_site_is_not_found() -> None:
    world = make_geo_world()

    with pytest.raises(WorkSiteNotFoundError):
        await delete(world, uuid4())
    with pytest.raises(WorkSiteNotFoundError):
        await update(world, make_site())


@pytest.mark.parametrize(
    ("field", "value", "valid"),
    [
        ("radiusMeters", 19, False),
        ("radiusMeters", 20, True),
        ("radiusMeters", 5000, True),
        ("radiusMeters", 5001, False),
        ("latitude", 90, True),
        ("latitude", -90.0001, False),
        ("longitude", 180, True),
        ("longitude", 180.5, False),
        ("name", "", False),
        ("name", "x" * 81, False),
        ("name", "x" * 80, True),
    ],
)
def test_request_limits(field, value, valid) -> None:
    payload = {"name": "Matriz", "latitude": -8.0, "longitude": -34.9, "radiusMeters": 100}
    payload[field] = value

    if valid:
        CreateWorkSiteRequest.model_validate(payload)
    else:
        with pytest.raises(ValidationError):
            CreateWorkSiteRequest.model_validate(payload)


@pytest.mark.parametrize("action", ["deactivate", "delete"])
async def test_last_active_site_is_protected_in_enforce(action) -> None:
    only = make_site()
    world = make_geo_world(GeolocationMode.ENFORCE, [only, make_site("Velha", active=False)])

    with pytest.raises(NoActiveSiteError):
        if action == "delete":
            await delete(world, only.id)
        else:
            await update(world, only, is_active=False)

    assert world.sites.sites[only.id].is_active
    assert world.audit.events == []


async def test_inactive_site_can_be_deleted_in_enforce_and_others_with_a_spare() -> None:
    matriz, filial, velha = make_site(), make_site("Filial"), make_site("Velha", active=False)
    world = make_geo_world(GeolocationMode.ENFORCE, [matriz, filial, velha])

    await delete(world, velha.id)
    await update(world, filial, is_active=False)

    assert set(world.sites.sites) == {matriz.id, filial.id}


@pytest.mark.parametrize("mode", [GeolocationMode.RECORD, GeolocationMode.OFF])
async def test_last_active_site_can_be_removed_outside_enforce(mode) -> None:
    only = make_site()
    world = make_geo_world(mode, [only])

    await update(world, only, is_active=False)
    await delete(world, only.id)

    assert world.sites.sites == {}


async def test_deleting_a_site_keeps_recorded_locations() -> None:
    site = make_site()
    world = make_geo_world(sites=[site])
    location = make_location(uuid4(), make_geo_world().clock.now().date())
    await world.locations.add(location)

    await delete(world, site.id)

    assert world.locations.locations[location.punch_id].site_name == "Matriz"

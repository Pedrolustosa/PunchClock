from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from punch_clock.core.dependencies import (
    AcknowledgeNoticeHandlerDep,
    ChangeModeHandlerDep,
    CreateWorkSiteHandlerDep,
    DeleteWorkSiteHandlerDep,
    GetGeolocationSettingsHandlerDep,
    ListPunchLocationsHandlerDep,
    ListWorkSitesHandlerDep,
    PurgeLocationsHandlerDep,
    UpdateWorkSiteHandlerDep,
)
from punch_clock.core.security import ActorDep, CurrentUserDep, require_roles
from punch_clock.modules.geolocation.application.commands.acknowledge_notice_command import (
    AcknowledgeNoticeCommand,
)
from punch_clock.modules.geolocation.application.commands.change_mode_command import (
    ChangeModeCommand,
)
from punch_clock.modules.geolocation.application.commands.create_work_site_command import (
    CreateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.commands.delete_work_site_command import (
    DeleteWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.commands.purge_command import PurgeCommand
from punch_clock.modules.geolocation.application.commands.update_work_site_command import (
    UpdateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.dtos.geolocation_settings_dto import (
    GeolocationSettingsDto,
)
from punch_clock.modules.geolocation.application.dtos.purge_result_dto import PurgeResultDto
from punch_clock.modules.geolocation.application.dtos.work_site_dto import WorkSiteDto
from punch_clock.modules.geolocation.application.queries.get_settings_query import (
    GetSettingsQuery,
)
from punch_clock.modules.geolocation.application.queries.list_punch_locations_query import (
    ListPunchLocationsQuery,
)
from punch_clock.modules.geolocation.application.queries.list_work_sites_query import (
    ListWorkSitesQuery,
)
from punch_clock.modules.geolocation.application.requests.change_mode_request import (
    ChangeModeRequest,
)
from punch_clock.modules.geolocation.application.requests.create_work_site_request import (
    CreateWorkSiteRequest,
)
from punch_clock.modules.geolocation.application.requests.list_punch_locations_params import (
    ListPunchLocationsParams,
)
from punch_clock.modules.geolocation.application.requests.purge_request import PurgeRequest
from punch_clock.modules.geolocation.application.requests.update_work_site_request import (
    UpdateWorkSiteRequest,
)
from punch_clock.modules.geolocation.application.responses.paged_punch_locations_response import (
    PagedPunchLocationsResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(tags=["Geolocation"])

admin_only = [Depends(require_roles(UserRole.ADMIN))]
reviewers = [Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))]


@router.get("/api/work-sites", dependencies=admin_only)
async def list_work_sites(handler: ListWorkSitesHandlerDep) -> list[WorkSiteDto]:
    return await handler.handle(ListWorkSitesQuery())


@router.post("/api/work-sites", status_code=status.HTTP_201_CREATED, dependencies=admin_only)
async def create_work_site(
    request: CreateWorkSiteRequest, actor: ActorDep, handler: CreateWorkSiteHandlerDep
) -> WorkSiteDto:
    return await handler.handle(
        CreateWorkSiteCommand(
            actor_id=actor.user_id,
            name=request.name,
            latitude=request.latitude,
            longitude=request.longitude,
            radius_meters=request.radius_meters,
            is_active=request.is_active,
        )
    )


@router.put("/api/work-sites/{site_id}", dependencies=admin_only)
async def update_work_site(
    site_id: UUID,
    request: UpdateWorkSiteRequest,
    actor: ActorDep,
    handler: UpdateWorkSiteHandlerDep,
) -> WorkSiteDto:
    return await handler.handle(
        UpdateWorkSiteCommand(
            actor_id=actor.user_id,
            site_id=site_id,
            name=request.name,
            latitude=request.latitude,
            longitude=request.longitude,
            radius_meters=request.radius_meters,
            is_active=request.is_active,
        )
    )


@router.delete(
    "/api/work-sites/{site_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=admin_only,
)
async def delete_work_site(
    site_id: UUID, actor: ActorDep, handler: DeleteWorkSiteHandlerDep
) -> None:
    await handler.handle(DeleteWorkSiteCommand(actor_id=actor.user_id, site_id=site_id))


@router.get("/api/geolocation/settings")
async def get_geolocation_settings(
    current_user: CurrentUserDep, handler: GetGeolocationSettingsHandlerDep
) -> GeolocationSettingsDto:
    return await handler.handle(GetSettingsQuery(user_id=current_user.user_id))


@router.put("/api/geolocation/settings", dependencies=admin_only)
async def change_geolocation_mode(
    request: ChangeModeRequest, actor: ActorDep, handler: ChangeModeHandlerDep
) -> GeolocationSettingsDto:
    return await handler.handle(ChangeModeCommand(actor_id=actor.user_id, mode=request.mode))


@router.post("/api/geolocation/acknowledge", status_code=status.HTTP_204_NO_CONTENT)
async def acknowledge_location_notice(
    current_user: CurrentUserDep, handler: AcknowledgeNoticeHandlerDep
) -> None:
    await handler.handle(AcknowledgeNoticeCommand(user_id=current_user.user_id))


@router.post("/api/geolocation/purge", dependencies=admin_only)
async def purge_coordinates(
    request: PurgeRequest, actor: ActorDep, handler: PurgeLocationsHandlerDep
) -> PurgeResultDto:
    return await handler.handle(
        PurgeCommand(actor_id=actor.user_id, older_than_days=request.older_than_days)
    )


@router.get("/api/punch-locations", dependencies=reviewers)
async def list_punch_locations(
    params: Annotated[ListPunchLocationsParams, Query()],
    actor: ActorDep,
    handler: ListPunchLocationsHandlerDep,
) -> PagedPunchLocationsResponse:
    return await handler.handle(
        ListPunchLocationsQuery(
            actor=actor,
            date_from=params.date_from,
            date_to=params.date_to,
            user_id=params.user_id,
            status=params.status,
            page=params.page,
            page_size=params.page_size,
        )
    )

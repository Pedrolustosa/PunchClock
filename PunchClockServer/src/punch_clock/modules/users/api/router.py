from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends

from punch_clock.core.dependencies import (
    AssignRoleHandlerDep,
    GetProfileHandlerDep,
    RemoveRoleHandlerDep,
    UpdateProfileHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.auth.application.refresh_cookie import REFRESH_COOKIE
from punch_clock.modules.users.application.commands.assign_role_command import AssignRoleCommand
from punch_clock.modules.users.application.commands.remove_role_command import RemoveRoleCommand
from punch_clock.modules.users.application.commands.update_profile_command import (
    UpdateProfileCommand,
)
from punch_clock.modules.users.application.dtos.profile_dto import ProfileDto
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.queries.get_profile_query import GetProfileQuery
from punch_clock.modules.users.application.requests.assign_role_request import AssignRoleRequest
from punch_clock.modules.users.application.requests.update_profile_request import (
    UpdateProfileRequest,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/users", tags=["Users"])

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


@router.get("/me")
async def get_me(current_user: CurrentUserDep, handler: GetProfileHandlerDep) -> ProfileDto:
    return await handler.handle(GetProfileQuery(user_id=current_user.user_id))


@router.put("/me")
async def update_me(
    request: UpdateProfileRequest,
    current_user: CurrentUserDep,
    handler: UpdateProfileHandlerDep,
    refresh_cookie: RefreshCookie = None,
) -> UserDto:
    return await handler.handle(
        UpdateProfileCommand(
            user_id=current_user.user_id,
            full_name=request.full_name,
            phone_number=request.phone_number,
            current_password=request.current_password,
            new_password=request.new_password,
            refresh_token=refresh_cookie,
        )
    )


@router.post("/{user_id}/roles", dependencies=[Depends(require_roles(UserRole.ADMIN))])
async def assign_role(
    user_id: UUID,
    request: AssignRoleRequest,
    current_user: CurrentUserDep,
    handler: AssignRoleHandlerDep,
) -> UserDto:
    return await handler.handle(
        AssignRoleCommand(user_id=user_id, role=request.role, actor_id=current_user.user_id)
    )


@router.delete("/{user_id}/roles/{role}", dependencies=[Depends(require_roles(UserRole.ADMIN))])
async def remove_role(
    user_id: UUID,
    role: UserRole,
    current_user: CurrentUserDep,
    handler: RemoveRoleHandlerDep,
) -> UserDto:
    return await handler.handle(
        RemoveRoleCommand(user_id=user_id, role=role, actor_id=current_user.user_id)
    )

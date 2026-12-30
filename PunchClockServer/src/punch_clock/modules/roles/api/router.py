from fastapi import APIRouter, Depends

from punch_clock.core.dependencies import ListRolesHandlerDep
from punch_clock.core.security import require_roles
from punch_clock.modules.roles.application.dtos.role_dto import RoleDto
from punch_clock.modules.roles.application.queries.list_roles_query import ListRolesQuery
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES

router = APIRouter(prefix="/api/roles", tags=["Roles"])


@router.get("", dependencies=[Depends(require_roles(*COMPANY_ROLES))])
async def list_roles(handler: ListRolesHandlerDep) -> list[RoleDto]:
    return await handler.handle(ListRolesQuery())

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from punch_clock.core.dependencies import GetTeamSummaryHandlerDep, GetTeamTodayHandlerDep
from punch_clock.core.security import ActorDep, require_roles
from punch_clock.modules.team_dashboard.application.queries.get_team_summary_query import (
    GetTeamSummaryQuery,
)
from punch_clock.modules.team_dashboard.application.queries.get_team_today_query import (
    GetTeamTodayQuery,
)
from punch_clock.modules.team_dashboard.application.requests.team_dashboard_params import (
    TeamDashboardParams,
)
from punch_clock.modules.team_dashboard.application.responses.team_summary_response import (
    TeamSummaryResponse,
)
from punch_clock.modules.team_dashboard.application.responses.team_today_response import (
    TeamTodayResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(
    prefix="/api/team-dashboard",
    tags=["TeamDashboard"],
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))],
)


@router.get("/today")
async def get_team_today(
    params: Annotated[TeamDashboardParams, Query()],
    actor: ActorDep,
    handler: GetTeamTodayHandlerDep,
) -> TeamTodayResponse:
    return await handler.handle(GetTeamTodayQuery(department=params.department, actor=actor))


@router.get("/summary")
async def get_team_summary(
    params: Annotated[TeamDashboardParams, Query()],
    actor: ActorDep,
    handler: GetTeamSummaryHandlerDep,
) -> TeamSummaryResponse:
    return await handler.handle(GetTeamSummaryQuery(department=params.department, actor=actor))

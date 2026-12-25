from typing import Annotated

from fastapi import APIRouter, Depends, Query

from punch_clock.core.dependencies import (
    BalancesHandlerDep,
    MonthlySummaryHandlerDep,
    OccurrencesHandlerDep,
    ReportFiltersHandlerDep,
)
from punch_clock.core.security import ActorDep, require_roles
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.application.queries.report_filters_query import (
    ReportFiltersQuery,
)
from punch_clock.modules.reports.application.requests.balances_params import BalancesParams
from punch_clock.modules.reports.application.requests.monthly_summary_params import (
    MonthlySummaryParams,
)
from punch_clock.modules.reports.application.requests.occurrences_params import (
    OccurrencesParams,
)
from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.reports.application.responses.balances_response import (
    BalancesResponse,
)
from punch_clock.modules.reports.application.responses.monthly_summary_response import (
    MonthlySummaryResponse,
)
from punch_clock.modules.reports.application.responses.occurrences_response import (
    OccurrencesResponse,
)
from punch_clock.modules.reports.application.responses.report_filters_response import (
    ReportFiltersResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(
    prefix="/api/reports",
    tags=["Reports"],
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.MANAGER))],
)


def to_filter(params: ReportFiltersParams) -> EmployeeFilter:
    return EmployeeFilter(status=params.status, department=params.department, search=params.search)


@router.get("/filters")
async def get_report_filters(
    actor: ActorDep, handler: ReportFiltersHandlerDep
) -> ReportFiltersResponse:
    return await handler.handle(ReportFiltersQuery(actor=actor))


@router.get("/monthly-summary")
async def get_monthly_summary(
    params: Annotated[MonthlySummaryParams, Query()],
    actor: ActorDep,
    handler: MonthlySummaryHandlerDep,
) -> MonthlySummaryResponse:
    return await handler.handle(
        MonthlySummaryQuery(
            month=params.month,
            filters=to_filter(params),
            sort_by=params.sort_by,
            direction=params.direction,
            actor=actor,
        )
    )


@router.get("/occurrences")
async def get_occurrences(
    params: Annotated[OccurrencesParams, Query()],
    actor: ActorDep,
    handler: OccurrencesHandlerDep,
) -> OccurrencesResponse:
    return await handler.handle(
        OccurrencesQuery(
            date_from=params.date_from,
            date_to=params.date_to,
            types=tuple(params.types),
            filters=to_filter(params),
            page=params.page,
            page_size=params.page_size,
            actor=actor,
        )
    )


@router.get("/hour-bank-balances")
async def get_hour_bank_balances(
    params: Annotated[BalancesParams, Query()],
    actor: ActorDep,
    handler: BalancesHandlerDep,
) -> BalancesResponse:
    return await handler.handle(
        BalancesQuery(
            filters=to_filter(params),
            sort_by=params.sort_by,
            direction=params.direction,
            actor=actor,
        )
    )

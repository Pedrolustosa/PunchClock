from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from punch_clock.core.dependencies import (
    ExportBalancesHandlerDep,
    ExportMonthlySummaryHandlerDep,
    ExportOccurrencesHandlerDep,
    ExportTimesheetHandlerDep,
)
from punch_clock.core.security import CurrentUserDep, require_roles
from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.queries.export_balances_query import (
    ExportBalancesQuery,
)
from punch_clock.modules.exports.application.queries.export_monthly_summary_query import (
    ExportMonthlySummaryQuery,
)
from punch_clock.modules.exports.application.queries.export_occurrences_query import (
    ExportOccurrencesQuery,
)
from punch_clock.modules.exports.application.queries.export_timesheet_query import (
    ExportTimesheetQuery,
)
from punch_clock.modules.exports.application.requests.balances_export_params import (
    BalancesExportParams,
)
from punch_clock.modules.exports.application.requests.monthly_summary_export_params import (
    MonthlySummaryExportParams,
)
from punch_clock.modules.exports.application.requests.occurrences_export_params import (
    OccurrencesExportParams,
)
from punch_clock.modules.exports.application.requests.timesheet_export_params import (
    TimesheetExportParams,
)
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.requests.report_filters_params import (
    ReportFiltersParams,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/exports", tags=["Exports"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]


def content_disposition(file_name: str) -> str:
    ascii_name = file_name.encode("ascii", errors="ignore").decode("ascii").replace('"', "")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(file_name, safe='')}"


def file_response(exported: ExportedFile) -> Response:
    return Response(
        content=exported.content,
        media_type=exported.content_type,
        headers={
            "Content-Disposition": content_disposition(exported.file_name),
            "Cache-Control": "no-store",
        },
    )


def to_filter(params: ReportFiltersParams) -> EmployeeFilter:
    return EmployeeFilter(status=params.status, department=params.department, search=params.search)


@router.get("/timesheet/me", response_class=Response)
async def export_my_timesheet(
    params: Annotated[TimesheetExportParams, Query()],
    current_user: CurrentUserDep,
    handler: ExportTimesheetHandlerDep,
) -> Response:
    return file_response(
        await handler.handle(
            ExportTimesheetQuery(
                actor_id=current_user.user_id,
                user_id=current_user.user_id,
                month=params.month,
                format=params.format,
                lang=params.lang,
            )
        )
    )


@router.get("/timesheet/{user_id}", response_class=Response, dependencies=admin_only)
async def export_employee_timesheet(
    user_id: UUID,
    params: Annotated[TimesheetExportParams, Query()],
    current_user: CurrentUserDep,
    handler: ExportTimesheetHandlerDep,
) -> Response:
    return file_response(
        await handler.handle(
            ExportTimesheetQuery(
                actor_id=current_user.user_id,
                user_id=user_id,
                month=params.month,
                format=params.format,
                lang=params.lang,
            )
        )
    )


@router.get("/reports/monthly-summary", response_class=Response, dependencies=admin_only)
async def export_monthly_summary(
    params: Annotated[MonthlySummaryExportParams, Query()],
    current_user: CurrentUserDep,
    handler: ExportMonthlySummaryHandlerDep,
) -> Response:
    return file_response(
        await handler.handle(
            ExportMonthlySummaryQuery(
                actor_id=current_user.user_id,
                report=MonthlySummaryQuery(
                    month=params.month,
                    filters=to_filter(params),
                    sort_by=params.sort_by,
                    direction=params.direction,
                ),
                format=params.format,
                lang=params.lang,
            )
        )
    )


@router.get("/reports/occurrences", response_class=Response, dependencies=admin_only)
async def export_occurrences(
    params: Annotated[OccurrencesExportParams, Query()],
    current_user: CurrentUserDep,
    handler: ExportOccurrencesHandlerDep,
) -> Response:
    return file_response(
        await handler.handle(
            ExportOccurrencesQuery(
                actor_id=current_user.user_id,
                date_from=params.date_from,
                date_to=params.date_to,
                types=tuple(params.types),
                filters=to_filter(params),
                format=params.format,
                lang=params.lang,
            )
        )
    )


@router.get("/reports/hour-bank-balances", response_class=Response, dependencies=admin_only)
async def export_hour_bank_balances(
    params: Annotated[BalancesExportParams, Query()],
    current_user: CurrentUserDep,
    handler: ExportBalancesHandlerDep,
) -> Response:
    return file_response(
        await handler.handle(
            ExportBalancesQuery(
                actor_id=current_user.user_id,
                report=BalancesQuery(
                    filters=to_filter(params),
                    sort_by=params.sort_by,
                    direction=params.direction,
                ),
                format=params.format,
                lang=params.lang,
            )
        )
    )

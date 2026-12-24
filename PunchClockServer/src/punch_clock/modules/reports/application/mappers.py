from collections.abc import Mapping
from uuid import UUID

from punch_clock.modules.reports.application.dtos.balance_row_dto import BalanceRowDto
from punch_clock.modules.reports.application.dtos.balance_totals_dto import BalanceTotalsDto
from punch_clock.modules.reports.application.dtos.monthly_summary_row_dto import (
    MonthlySummaryRowDto,
)
from punch_clock.modules.reports.application.dtos.monthly_summary_totals_dto import (
    MonthlySummaryTotalsDto,
)
from punch_clock.modules.reports.application.dtos.occurrence_dto import OccurrenceDto
from punch_clock.modules.reports.application.dtos.report_employee_dto import ReportEmployeeDto
from punch_clock.modules.reports.domain.hour_bank_balances import BalanceRow, BalanceTotals
from punch_clock.modules.reports.domain.monthly_summary import (
    MonthlySummaryRow,
    MonthlySummaryTotals,
)
from punch_clock.modules.reports.domain.occurrences import Occurrence
from punch_clock.modules.users.domain.user import User


def to_report_employee_dto(user: User) -> ReportEmployeeDto:
    return ReportEmployeeDto(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        registration_number=user.registration_number,
        department=user.department,
        job_title=user.job_title,
        is_active=user.is_active,
    )


def to_monthly_summary_row_dto(
    row: MonthlySummaryRow, users: Mapping[UUID, User]
) -> MonthlySummaryRowDto:
    return MonthlySummaryRowDto(
        employee=to_report_employee_dto(users[row.user_id]),
        expected_seconds=row.expected_seconds,
        worked_seconds=row.worked_seconds,
        balance_seconds=row.balance_seconds,
        overtime_seconds=row.overtime_seconds,
        deficit_seconds=row.deficit_seconds,
        late_seconds=row.late_seconds,
        early_leave_seconds=row.early_leave_seconds,
        unjustified_absence_days=row.unjustified_absence_days,
        incomplete_days=row.incomplete_days,
        days_with_records=row.days_with_records,
    )


def to_monthly_summary_totals_dto(totals: MonthlySummaryTotals) -> MonthlySummaryTotalsDto:
    return MonthlySummaryTotalsDto(
        employee_count=totals.employee_count,
        expected_seconds=totals.expected_seconds,
        worked_seconds=totals.worked_seconds,
        balance_seconds=totals.balance_seconds,
        overtime_seconds=totals.overtime_seconds,
        deficit_seconds=totals.deficit_seconds,
        late_seconds=totals.late_seconds,
        early_leave_seconds=totals.early_leave_seconds,
        unjustified_absence_days=totals.unjustified_absence_days,
        incomplete_days=totals.incomplete_days,
        days_with_records=totals.days_with_records,
    )


def to_occurrence_dto(occurrence: Occurrence, users: Mapping[UUID, User]) -> OccurrenceDto:
    return OccurrenceDto(
        date=occurrence.day,
        weekday=occurrence.weekday,
        employee=to_report_employee_dto(users[occurrence.user_id]),
        type=occurrence.type,
        value_seconds=occurrence.value_seconds,
    )


def to_balance_row_dto(row: BalanceRow, users: Mapping[UUID, User]) -> BalanceRowDto:
    return BalanceRowDto(
        employee=to_report_employee_dto(users[row.user_id]),
        balance_seconds=row.balance_seconds,
        calculated_seconds=row.calculated_seconds,
        adjustments_seconds=row.adjustments_seconds,
        since=row.since,
    )


def to_balance_totals_dto(totals: BalanceTotals) -> BalanceTotalsDto:
    return BalanceTotalsDto(
        employee_count=totals.employee_count,
        positive_seconds=totals.positive_seconds,
        negative_seconds=totals.negative_seconds,
        net_seconds=totals.net_seconds,
    )

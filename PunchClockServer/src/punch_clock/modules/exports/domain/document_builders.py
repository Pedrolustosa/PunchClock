from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    CellValue,
    ExportColumn,
    ExportDocument,
    ExportSummaryItem,
    ExportTable,
)
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.formatters import (
    format_date,
    format_date_time,
    format_month,
)
from punch_clock.modules.exports.domain.labels import label
from punch_clock.modules.exports.domain.report_filters_summary import ReportFilterSummary
from punch_clock.modules.reports.application.dtos.occurrence_dto import OccurrenceDto
from punch_clock.modules.reports.application.dtos.report_employee_dto import ReportEmployeeDto
from punch_clock.modules.reports.application.responses.balances_response import (
    BalancesResponse,
)
from punch_clock.modules.reports.application.responses.monthly_summary_response import (
    MonthlySummaryResponse,
)
from punch_clock.modules.schedules.application.work_schedule import Weekday, WorkSchedule
from punch_clock.modules.timesheets.application.dtos.timesheet_day_dto import TimesheetDayDto
from punch_clock.modules.timesheets.application.responses.timesheet_response import (
    TimesheetResponse,
)

PUNCH_COLUMNS: tuple[tuple[str, str], ...] = (
    ("entry", "Entry"),
    ("lunchStart", "LunchStart"),
    ("lunchEnd", "LunchEnd"),
    ("exit", "Exit"),
)
ADJUSTED_ORIGIN = "Adjustment"
NOT_AVAILABLE = "-"
WEEKDAYS = list(Weekday)


def column(lang: ExportLang, key: str, kind: ColumnKind, signed: bool = False) -> ExportColumn:
    return ExportColumn(key=key, label=label(lang, f"col.{key}"), kind=kind, signed=signed)


def summary_item(
    lang: ExportLang, key: str, kind: ColumnKind, value: CellValue, signed: bool = False
) -> ExportSummaryItem:
    return ExportSummaryItem(label=label(lang, key), kind=kind, value=value, signed=signed)


def as_utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment


def or_not_available(value: str | None) -> str:
    return value.strip() if value and value.strip() else NOT_AVAILABLE


def schedule_summary(lang: ExportLang, schedule: WorkSchedule) -> str:
    days = [day for day in WEEKDAYS if day in schedule.work_days]
    indexes = [WEEKDAYS.index(day) for day in days]
    names = [label(lang, f"weekday.{day.value}").lower() for day in days]
    is_range = len(days) > 2 and indexes == list(range(indexes[0], indexes[-1] + 1))
    return label(
        lang,
        "schedule.summary",
        start=f"{schedule.start_time:%H:%M}",
        end=f"{schedule.end_time:%H:%M}",
        lunch=schedule.lunch_minutes,
        tolerance=schedule.tolerance_minutes,
        days=f"{names[0]}–{names[-1]}" if is_range else ", ".join(names),
    )


def month_status(lang: ExportLang, closed_at: datetime | None, time_zone: ZoneInfo) -> str:
    if closed_at is None:
        return label(lang, "meta.monthOpen")
    closed_on = as_utc(closed_at).astimezone(time_zone).date()
    return label(lang, "meta.monthClosed", date=format_date(closed_on, lang))


def punch_time(day: TimesheetDayDto, punch_type: str, time_zone: ZoneInfo) -> str | None:
    punch = next((item for item in day.punches if item.type == punch_type), None)
    if punch is None:
        return None
    text = f"{as_utc(punch.punched_at).astimezone(time_zone):%H:%M}"
    return f"{text}*" if punch.origin == ADJUSTED_ORIGIN else text


def day_status(lang: ExportLang, day: TimesheetDayDto) -> str | None:
    parts: list[str] = []
    if day.holiday is not None:
        parts.append(label(lang, "status.holiday", name=day.holiday.name))
    if day.absence is not None:
        parts.append(label(lang, f"absence.{day.absence.kind}"))
    if day.is_unjustified_absence:
        parts.append(label(lang, "status.unjustified"))
    if day.is_incomplete:
        parts.append(label(lang, "status.incomplete"))
    return " / ".join(parts) or None


def timesheet_row(lang: ExportLang, day: TimesheetDayDto, time_zone: ZoneInfo) -> list[CellValue]:
    counts = day.counts_for_balance
    return [
        day.date,
        label(lang, f"weekday.{day.weekday.value}"),
        *(punch_time(day, punch_type, time_zone) for _, punch_type in PUNCH_COLUMNS),
        day.worked_seconds if day.punches else None,
        day.expected_seconds if counts else None,
        day.balance_seconds if counts else None,
        day.late_seconds if counts else None,
        day.early_leave_seconds if counts else None,
        day_status(lang, day),
    ]


def build_timesheet_document(
    lang: ExportLang,
    employee: ReportEmployeeDto,
    timesheet: TimesheetResponse,
    schedule: WorkSchedule,
    time_zone: ZoneInfo,
    generated_at: datetime,
    partial: bool,
) -> ExportDocument:
    totals = timesheet.totals
    columns = [
        column(lang, "date", ColumnKind.DATE),
        column(lang, "weekday", ColumnKind.TEXT),
        *(column(lang, key, ColumnKind.TIME) for key, _ in PUNCH_COLUMNS),
        column(lang, "worked", ColumnKind.DURATION),
        column(lang, "expected", ColumnKind.DURATION),
        column(lang, "balance", ColumnKind.DURATION, signed=True),
        column(lang, "late", ColumnKind.DURATION),
        column(lang, "earlyLeave", ColumnKind.DURATION),
        column(lang, "status", ColumnKind.BADGE),
    ]
    table = ExportTable(
        sheet_name=label(lang, "sheet.timesheet"),
        columns=columns,
        rows=[timesheet_row(lang, day, time_zone) for day in timesheet.days],
        totals=[
            label(lang, "total"),
            None,
            *(None for _ in PUNCH_COLUMNS),
            totals.worked_seconds,
            totals.expected_seconds,
            totals.balance_seconds,
            totals.late_seconds,
            totals.early_leave_seconds,
            None,
        ],
        summary=[
            summary_item(lang, "col.expected", ColumnKind.DURATION, totals.expected_seconds),
            summary_item(lang, "col.worked", ColumnKind.DURATION, totals.worked_seconds),
            summary_item(
                lang, "col.balance", ColumnKind.DURATION, totals.balance_seconds, signed=True
            ),
            summary_item(lang, "col.overtime", ColumnKind.DURATION, totals.overtime_seconds),
            summary_item(lang, "col.absences", ColumnKind.INTEGER, totals.unjustified_absence_days),
            summary_item(lang, "col.late", ColumnKind.DURATION, totals.late_seconds),
            summary_item(lang, "col.earlyLeave", ColumnKind.DURATION, totals.early_leave_seconds),
            summary_item(lang, "col.incomplete", ColumnKind.INTEGER, totals.incomplete_days),
        ],
    )
    closed_at = timesheet.closure.closed_at if timesheet.closure else None
    notes = [label(lang, "note.adjusted")]
    if partial:
        notes.append(label(lang, "note.partialMonth"))
    return ExportDocument(
        title=label(lang, "title.timesheet"),
        metadata=[
            (label(lang, "meta.employee"), employee.full_name),
            (label(lang, "meta.registration"), or_not_available(employee.registration_number)),
            (label(lang, "meta.department"), or_not_available(employee.department)),
            (label(lang, "meta.jobTitle"), or_not_available(employee.job_title)),
            (label(lang, "meta.month"), format_month(timesheet.month, lang)),
            (label(lang, "meta.schedule"), schedule_summary(lang, schedule)),
            (label(lang, "meta.monthStatus"), month_status(lang, closed_at, time_zone)),
            (label(lang, "meta.generatedAt"), format_date_time(generated_at, lang)),
        ],
        tables=[table],
        notes=notes,
        signature_lines=True,
    )


def build_monthly_summary_document(
    lang: ExportLang,
    report: MonthlySummaryResponse,
    filters: ReportFilterSummary,
    closed_at: datetime | None,
    time_zone: ZoneInfo,
    generated_at: datetime,
    partial: bool,
) -> ExportDocument:
    totals = report.totals
    table = ExportTable(
        sheet_name=label(lang, "sheet.summary"),
        columns=[
            column(lang, "employee", ColumnKind.TEXT),
            column(lang, "email", ColumnKind.TEXT),
            column(lang, "expected", ColumnKind.DURATION),
            column(lang, "worked", ColumnKind.DURATION),
            column(lang, "balance", ColumnKind.DURATION, signed=True),
            column(lang, "overtime", ColumnKind.DURATION),
            column(lang, "absences", ColumnKind.INTEGER),
            column(lang, "late", ColumnKind.DURATION),
            column(lang, "incomplete", ColumnKind.INTEGER),
        ],
        rows=[
            [
                row.employee.full_name,
                row.employee.email,
                row.expected_seconds,
                row.worked_seconds,
                row.balance_seconds,
                row.overtime_seconds,
                row.unjustified_absence_days,
                row.late_seconds,
                row.incomplete_days,
            ]
            for row in report.items
        ],
        totals=[
            label(lang, "totals.employees", count=totals.employee_count),
            None,
            totals.expected_seconds,
            totals.worked_seconds,
            totals.balance_seconds,
            totals.overtime_seconds,
            totals.unjustified_absence_days,
            totals.late_seconds,
            totals.incomplete_days,
        ],
    )
    return ExportDocument(
        title=label(lang, "title.monthlySummary"),
        metadata=[
            (label(lang, "meta.month"), format_month(report.month, lang)),
            (label(lang, "meta.monthStatus"), month_status(lang, closed_at, time_zone)),
            (label(lang, "meta.filters"), filters.describe(lang)),
            (label(lang, "meta.generatedAt"), format_date_time(generated_at, lang)),
        ],
        tables=[table],
        notes=[label(lang, "note.partialMonth")] if partial else [],
    )


def build_occurrences_document(
    lang: ExportLang,
    date_from: date,
    date_to: date,
    items: Sequence[OccurrenceDto],
    summary: Mapping[str, int],
    filters: ReportFilterSummary,
    generated_at: datetime,
) -> ExportDocument:
    table = ExportTable(
        sheet_name=label(lang, "sheet.occurrences"),
        columns=[
            column(lang, "date", ColumnKind.DATE),
            column(lang, "weekday", ColumnKind.TEXT),
            column(lang, "employee", ColumnKind.TEXT),
            column(lang, "email", ColumnKind.TEXT),
            column(lang, "type", ColumnKind.BADGE),
            column(lang, "value", ColumnKind.DURATION),
        ],
        rows=[
            [
                item.date,
                label(lang, f"weekday.{item.weekday}"),
                item.employee.full_name,
                item.employee.email,
                label(lang, f"occurrence.{item.type}"),
                item.value_seconds,
            ]
            for item in items
        ],
        summary=[
            summary_item(lang, f"occurrence.{kind}", ColumnKind.INTEGER, count)
            for kind, count in summary.items()
        ],
    )
    period = label(
        lang,
        "meta.periodRange",
        start=format_date(date_from, lang),
        end=format_date(date_to, lang),
    )
    return ExportDocument(
        title=label(lang, "title.occurrences"),
        metadata=[
            (label(lang, "meta.period"), period),
            (label(lang, "meta.filters"), filters.describe(lang)),
            (label(lang, "meta.generatedAt"), format_date_time(generated_at, lang)),
        ],
        tables=[table],
    )


def build_balances_document(
    lang: ExportLang,
    report: BalancesResponse,
    filters: ReportFilterSummary,
    generated_at: datetime,
) -> ExportDocument:
    table = ExportTable(
        sheet_name=label(lang, "sheet.balances"),
        columns=[
            column(lang, "employee", ColumnKind.TEXT),
            column(lang, "email", ColumnKind.TEXT),
            column(lang, "balance", ColumnKind.DURATION, signed=True),
            column(lang, "calculated", ColumnKind.DURATION, signed=True),
            column(lang, "adjustments", ColumnKind.DURATION, signed=True),
            column(lang, "since", ColumnKind.TEXT),
        ],
        rows=[
            [
                row.employee.full_name,
                row.employee.email,
                row.balance_seconds,
                row.calculated_seconds,
                row.adjustments_seconds,
                format_month(row.since, lang) if row.since else None,
            ]
            for row in report.items
        ],
        totals=[
            label(lang, "totals.employees", count=report.totals.employee_count),
            None,
            report.totals.net_seconds,
            sum(row.calculated_seconds for row in report.items),
            sum(row.adjustments_seconds for row in report.items),
            None,
        ],
    )
    return ExportDocument(
        title=label(lang, "title.balances"),
        metadata=[
            (label(lang, "meta.filters"), filters.describe(lang)),
            (label(lang, "meta.generatedAt"), format_date_time(generated_at, lang)),
        ],
        tables=[table],
    )

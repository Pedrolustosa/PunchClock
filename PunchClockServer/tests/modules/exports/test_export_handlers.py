import csv
import io
from datetime import date, timedelta
from uuid import uuid4

import pytest
from openpyxl import load_workbook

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
from punch_clock.modules.exports.domain.exceptions import ExportTooLargeError
from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.reports.application.collected_occurrences import CollectedOccurrences
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.exceptions import (
    FutureReportMonthError,
    InvalidReportPeriodError,
    ReportTooLargeError,
)
from punch_clock.modules.reports.domain.monthly_summary_sort import MonthlySummarySort
from punch_clock.modules.reports.domain.occurrences import Occurrence, OccurrenceType
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.timesheets.domain.exceptions import FutureMonthError
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.exceptions import BusinessRuleError, NotFoundError
from tests.fakes import InMemoryHolidayRepository, admin_actor
from tests.modules.audit.helpers import only_event
from tests.modules.exports.helpers import JOSE, ExportScenario
from tests.modules.reports.helpers import ADMIN, ANA, employee, weekdays
from tests.modules.timesheets.helpers import local_punch

CONTENT_TYPES = {
    ExportFormat.PDF: "application/pdf",
    ExportFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ExportFormat.CSV: "text/csv; charset=utf-8",
}
LATE_USER = employee("Lia Tardia", "lia@empresa.dev", "Ops", "L-1")


def timesheet_query(
    export_format: ExportFormat = ExportFormat.CSV,
    lang: ExportLang = ExportLang.PT,
    month: str | None = "2026-11",
    user_id=JOSE.id,
) -> ExportTimesheetQuery:
    return ExportTimesheetQuery(
        actor=admin_actor(ADMIN.id), user_id=user_id, month=month, format=export_format, lang=lang
    )


def csv_rows(content: bytes, delimiter: str = ";") -> list[list[str]]:
    return list(
        csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), delimiter=delimiter)
    )


async def test_timesheet_export_records_one_event_and_one_commit() -> None:
    scenario = ExportScenario()
    exported = await scenario.export_timesheet().handle(timesheet_query())

    event = only_event(scenario.audit, AuditAction.EXPORT_GENERATED)
    assert event.entity_type == "Export"
    assert event.entity_id == "Timesheet"
    assert event.actor_id == ADMIN.id
    assert event.subject_user_id == JOSE.id
    assert event.details == {
        "kind": "Timesheet",
        "format": "csv",
        "lang": "pt",
        "month": "2026-11",
        "rowCount": 30,
    }
    assert scenario.unit_of_work.commits == 1
    assert exported.file_name == "espelho-de-ponto_jose-da-conceicao_2026-11.csv"


async def test_timesheet_export_defaults_to_current_month() -> None:
    scenario = ExportScenario()
    exported = await scenario.export_timesheet().handle(timesheet_query(month=None))

    assert exported.file_name.endswith("_2026-12.csv")
    assert scenario.audit.events[0].details["rowCount"] == 31
    assert ["Mês em andamento: valores parciais"] in csv_rows(exported.content)


async def test_timesheet_future_month_is_rejected_without_event() -> None:
    scenario = ExportScenario()

    with pytest.raises(FutureMonthError) as error:
        await scenario.export_timesheet().handle(timesheet_query(month="2027-01"))

    assert isinstance(error.value, BusinessRuleError)
    assert scenario.audit.events == []
    assert scenario.unit_of_work.commits == 0


async def test_timesheet_of_unknown_user_is_not_found_without_event() -> None:
    scenario = ExportScenario()

    with pytest.raises(UserNotFoundError) as error:
        await scenario.export_timesheet().handle(timesheet_query(user_id=uuid4()))

    assert isinstance(error.value, NotFoundError)
    assert scenario.audit.events == []
    assert scenario.unit_of_work.commits == 0


async def test_closed_month_export_has_the_timesheet_numbers() -> None:
    scenario = ExportScenario(closed=("2026-11",))
    timesheet = await scenario.timesheets().build(JOSE.id, "2026-11")
    exported = await scenario.export_timesheet().handle(timesheet_query())

    rows = csv_rows(exported.content)
    assert ["Situação do mês", "Fechado em 24/12/2026"] in rows
    total = next(row for row in rows if row and row[0] == "Total")
    hours = [float(value.replace(",", ".")) for value in total[6:11]]
    totals = timesheet.totals
    assert hours == [
        round(seconds / 3600, 2)
        for seconds in (
            totals.worked_seconds,
            totals.expected_seconds,
            totals.balance_seconds,
            totals.late_seconds,
            totals.early_leave_seconds,
        )
    ]
    assert ["Faltas", str(totals.unjustified_absence_days)] in rows
    assert ["Incompletos", str(totals.incomplete_days)] in rows


@pytest.mark.parametrize("export_format", list(ExportFormat))
@pytest.mark.parametrize("lang", list(ExportLang))
async def test_timesheet_file_name_and_content_type(
    export_format: ExportFormat, lang: ExportLang
) -> None:
    scenario = ExportScenario()
    exported = await scenario.export_timesheet().handle(timesheet_query(export_format, lang))

    prefix = "espelho-de-ponto" if lang == ExportLang.PT else "timesheet"
    assert exported.file_name == f"{prefix}_jose-da-conceicao_2026-11.{export_format}"
    assert exported.content_type == CONTENT_TYPES[export_format]
    assert scenario.audit.events[0].details["format"] == str(export_format)
    assert scenario.audit.events[0].details["lang"] == str(lang)


async def test_xlsx_timesheet_has_real_dates_and_summable_durations() -> None:
    scenario = ExportScenario()
    timesheet = await scenario.timesheets().build(JOSE.id, "2026-11")
    exported = await scenario.export_timesheet().handle(timesheet_query(ExportFormat.XLSX))

    sheet = load_workbook(io.BytesIO(exported.content)).worksheets[0]
    assert sheet.title == "Espelho"
    rows = [row for row in sheet.iter_rows(values_only=True) if row[0] is not None]
    days = [row for row in rows if hasattr(row[0], "year")]
    assert len(days) == 30
    total = next(row for row in rows if row[0] == "Total")
    worked = sum(row[6] or 0 for row in days)
    assert worked == pytest.approx(total[6])
    assert total[6] == pytest.approx(timesheet.totals.worked_seconds / 3600)


async def monthly_export(scenario: ExportScenario, **changes) -> bytes:
    report = MonthlySummaryQuery(month="2026-11", **changes, actor=admin_actor())
    exported = await scenario.export_monthly().handle(
        ExportMonthlySummaryQuery(
            actor=admin_actor(ADMIN.id), report=report, format=ExportFormat.CSV
        )
    )
    return exported.content


async def test_monthly_summary_export_uses_filters_and_sorting() -> None:
    scenario = ExportScenario()
    filters = EmployeeFilter(status=EmployeeStatus.ACTIVE, department="rh")
    query = MonthlySummaryQuery(
        month="2026-11",
        filters=filters,
        sort_by=MonthlySummarySort.WORKED,
        direction=SortDirection.DESC,
        actor=admin_actor(),
    )
    screen = await scenario.monthly().handle(query)
    exported = await scenario.export_monthly().handle(
        ExportMonthlySummaryQuery(
            actor=admin_actor(ADMIN.id), report=query, format=ExportFormat.CSV, lang=ExportLang.EN
        )
    )

    rows = csv_rows(exported.content, ",")
    header = rows.index(
        [
            "Employee",
            "Email",
            "Expected (h)",
            "Worked (h)",
            "Balance (h)",
            "Overtime (h)",
            "Absences",
            "Late (h)",
            "Incomplete",
        ]
    )
    names = [row[0] for row in rows[header + 1 : header + 1 + len(screen.items)]]
    assert names == [item.employee.full_name for item in screen.items]
    assert rows[header + 1 + len(screen.items)][0] == f"{screen.totals.employee_count} employee(s)"
    assert ["Filters", "Department: rh | Status: Active"] in rows
    assert exported.file_name == "monthly-summary_2026-11.csv"

    event = only_event(scenario.audit, AuditAction.EXPORT_GENERATED)
    assert event.entity_id == "MonthlySummary"
    assert event.subject_user_id is None
    assert event.details == {
        "kind": "MonthlySummary",
        "format": "csv",
        "lang": "en",
        "month": "2026-11",
        "department": "rh",
        "status": "active",
        "search": None,
        "rowCount": len(screen.items),
    }
    assert scenario.unit_of_work.commits == 1


async def test_monthly_summary_export_marks_closed_month() -> None:
    rows = csv_rows(await monthly_export(ExportScenario(closed=("2026-11",))))

    assert ["Situação do mês", "Fechado em 24/12/2026"] in rows


async def test_monthly_summary_export_keeps_report_validations() -> None:
    scenario = ExportScenario()

    with pytest.raises(FutureReportMonthError):
        await scenario.export_monthly().handle(
            ExportMonthlySummaryQuery(
                actor=admin_actor(ADMIN.id),
                report=MonthlySummaryQuery(month="2027-01", actor=admin_actor()),
                format=ExportFormat.PDF,
            )
        )

    many = [
        employee(f"Pessoa {index}", f"p{index}@x.dev", None, f"P{index}") for index in range(501)
    ]
    crowded = ExportScenario(users=many, punches=[])
    with pytest.raises(ReportTooLargeError):
        await monthly_export(crowded)

    assert scenario.audit.events == [] and crowded.audit.events == []
    assert scenario.unit_of_work.commits == 0


def late_scenario() -> ExportScenario:
    punches = [
        punch
        for day in weekdays(date(2026, 11, 2), date(2026, 12, 4))
        for punch in (
            local_punch(LATE_USER.id, day, PunchType.ENTRY, 8, 30),
            local_punch(LATE_USER.id, day, PunchType.LUNCH_START, 12),
            local_punch(LATE_USER.id, day, PunchType.LUNCH_END, 13),
            local_punch(LATE_USER.id, day, PunchType.EXIT, 17, 30),
        )
    ]
    scenario = ExportScenario(users=[ADMIN, LATE_USER], punches=punches)
    scenario.holidays = InMemoryHolidayRepository()
    return scenario


def occurrences_query(**changes) -> ExportOccurrencesQuery:
    values = {
        "actor": admin_actor(ADMIN.id),
        "date_from": date(2026, 11, 1),
        "date_to": date(2026, 12, 4),
        "format": ExportFormat.CSV,
        "types": (OccurrenceType.LATE,),
    }
    return ExportOccurrencesQuery(**{**values, **changes})


async def test_occurrences_export_includes_every_row_not_just_a_page() -> None:
    scenario = late_scenario()
    page = await scenario.occurrences().handle(
        OccurrencesQuery(
            date_from=date(2026, 11, 1),
            date_to=date(2026, 12, 4),
            types=(OccurrenceType.LATE,),
            page_size=10,
            actor=admin_actor(),
        )
    )
    exported = await scenario.export_occurrences().handle(occurrences_query())

    assert (len(page.items), page.total_items) == (10, 25)
    rows = csv_rows(exported.content)
    data = [row for row in rows if row and row[0][:2].isdigit() and len(row) == 6]
    assert len(data) == 25
    assert ["Atraso", "25"] in rows
    assert ["Falta", "0"] in rows
    assert exported.file_name == "ocorrencias_2026-11-01_a_2026-12-04.csv"

    event = only_event(scenario.audit, AuditAction.EXPORT_GENERATED)
    assert event.details == {
        "kind": "Occurrences",
        "format": "csv",
        "lang": "pt",
        "dateFrom": date(2026, 11, 1),
        "dateTo": date(2026, 12, 4),
        "department": None,
        "status": "all",
        "search": None,
        "types": ["Late"],
        "rowCount": 25,
    }
    assert scenario.unit_of_work.commits == 1


class HugeOccurrences:
    def __init__(self, count: int) -> None:
        self.count = count

    async def collect(self, query: OccurrencesQuery) -> CollectedOccurrences:
        occurrence = Occurrence(
            date(2026, 11, 3), "Tuesday", ANA.id, ANA.full_name, OccurrenceType.LATE, 600
        )
        return CollectedOccurrences(
            occurrences=[occurrence] * self.count,
            employees={ANA.id: ANA},
            summary={OccurrenceType.LATE: self.count},
        )


async def test_occurrences_export_over_limit_is_rejected_without_event() -> None:
    scenario = ExportScenario()

    with pytest.raises(ExportTooLargeError) as error:
        await scenario.export_occurrences(HugeOccurrences(10_001)).handle(occurrences_query())

    assert isinstance(error.value, BusinessRuleError)
    assert "10000" in error.value.message
    assert scenario.audit.events == []
    assert scenario.unit_of_work.commits == 0


async def test_occurrences_export_at_the_limit_is_accepted() -> None:
    scenario = ExportScenario()

    await scenario.export_occurrences(HugeOccurrences(10_000)).handle(occurrences_query())

    assert scenario.audit.events[0].details["rowCount"] == 10_000


async def test_occurrences_export_keeps_period_validation() -> None:
    scenario = ExportScenario()

    with pytest.raises(InvalidReportPeriodError):
        await scenario.export_occurrences().handle(
            occurrences_query(date_to=date(2026, 11, 1) + timedelta(days=93))
        )
    with pytest.raises(InvalidReportPeriodError):
        await scenario.export_occurrences().handle(occurrences_query(date_to=date(2026, 12, 25)))

    assert scenario.audit.events == []


async def test_balances_export_has_rows_and_totals() -> None:
    scenario = ExportScenario()
    query = BalancesQuery(
        sort_by=BalanceSort.BALANCE, direction=SortDirection.DESC, actor=admin_actor()
    )
    screen = await scenario.balances().handle(query)
    exported = await scenario.export_balances().handle(
        ExportBalancesQuery(actor=admin_actor(ADMIN.id), report=query, format=ExportFormat.CSV)
    )

    rows = csv_rows(exported.content)
    header = rows.index(
        ["Funcionário", "E-mail", "Saldo (h)", "Calculado (h)", "Ajustes (h)", "Desde"]
    )
    body = rows[header + 1 : header + 1 + len(screen.items)]
    assert [row[0] for row in body] == [item.employee.full_name for item in screen.items]
    totals = rows[header + 1 + len(screen.items)]
    assert totals[0] == f"{screen.totals.employee_count} funcionário(s)"
    assert float(totals[2].replace(",", ".")) == round(screen.totals.net_seconds / 3600, 2)
    assert exported.file_name == "saldos-banco-de-horas_2026-12-24.csv"

    event = only_event(scenario.audit, AuditAction.EXPORT_GENERATED)
    assert event.entity_id == "HourBankBalances"
    assert event.details["rowCount"] == len(screen.items)
    assert scenario.unit_of_work.commits == 1


@pytest.mark.parametrize("export_format", list(ExportFormat))
@pytest.mark.parametrize("lang", list(ExportLang))
async def test_report_file_names_and_content_types(
    export_format: ExportFormat, lang: ExportLang
) -> None:
    scenario = ExportScenario()
    monthly = await scenario.export_monthly().handle(
        ExportMonthlySummaryQuery(
            actor=admin_actor(ADMIN.id),
            report=MonthlySummaryQuery(month="2026-11", actor=admin_actor()),
            format=export_format,
            lang=lang,
        )
    )
    occurrences = await scenario.export_occurrences().handle(
        occurrences_query(format=export_format, lang=lang, date_to=date(2026, 11, 30))
    )
    balances = await scenario.export_balances().handle(
        ExportBalancesQuery(
            actor=admin_actor(ADMIN.id),
            report=BalancesQuery(actor=admin_actor()),
            format=export_format,
            lang=lang,
        )
    )

    pt = lang == ExportLang.PT
    assert monthly.file_name == (
        f"{'resumo-mensal' if pt else 'monthly-summary'}_2026-11.{export_format}"
    )
    assert occurrences.file_name == (
        f"ocorrencias_2026-11-01_a_2026-11-30.{export_format}"
        if pt
        else f"occurrences_2026-11-01_to_2026-11-30.{export_format}"
    )
    assert balances.file_name == (
        f"{'saldos-banco-de-horas' if pt else 'hour-bank-balances'}_2026-12-24.{export_format}"
    )
    for exported in (monthly, occurrences, balances):
        assert exported.content_type == CONTENT_TYPES[export_format]
        assert exported.content
    assert len(scenario.audit.events) == 3
    assert scenario.unit_of_work.commits == 3


async def test_malicious_name_is_written_as_text() -> None:
    hacker = employee("=1+1", "hacker@empresa.dev", "TI", "H-1")
    punches = [
        local_punch(hacker.id, date(2026, 11, 3), PunchType.ENTRY, 8),
        local_punch(hacker.id, date(2026, 11, 3), PunchType.EXIT, 17),
    ]
    scenario = ExportScenario(users=[ADMIN, hacker], punches=punches)

    content = await monthly_export(scenario)
    assert "'=1+1" in [row[0] for row in csv_rows(content) if row]

    exported = await scenario.export_timesheet().handle(
        timesheet_query(ExportFormat.XLSX, user_id=hacker.id)
    )
    sheet = load_workbook(io.BytesIO(exported.content)).worksheets[0]
    name = next(cell for row in sheet.iter_rows() for cell in row if cell.value == "'=1+1")
    assert name.data_type == "s"
    assert exported.file_name == "espelho-de-ponto_11_2026-11.xlsx"

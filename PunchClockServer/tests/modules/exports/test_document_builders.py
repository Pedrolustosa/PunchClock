from datetime import date, datetime

import pytest

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.document_builders import (
    build_balances_document,
    build_monthly_summary_document,
    build_occurrences_document,
    build_timesheet_document,
)
from punch_clock.modules.exports.domain.export_document import ExportDocument
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.report_filters_summary import ReportFilterSummary
from punch_clock.modules.reports.application.mappers import to_report_employee_dto
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.modules.timesheets.application.timesheet_view import TimesheetView
from punch_clock.modules.users.domain.user import User
from tests.fakes import admin_actor
from tests.modules.exports.helpers import (
    ADJUSTED_DAY,
    EARLY_MINUTE_DAY,
    HOLIDAY_DAY,
    INCOMPLETE_DAY,
    JOSE,
    LATE_DAY,
    UNJUSTIFIED_DAY,
    VACATION_DAY,
    ExportScenario,
)
from tests.modules.timesheets.helpers import RECIFE

GENERATED_AT = datetime(2026, 12, 24, 12, 0, tzinfo=RECIFE)
ALL_TYPES = [str(kind) for kind in OccurrenceType]


async def view_of(scenario: ExportScenario, user: User, month: str) -> TimesheetView:
    return await scenario.timesheets().build_view(user.id, month)


def timesheet_document(view: TimesheetView, lang: ExportLang = ExportLang.PT) -> ExportDocument:
    return build_timesheet_document(
        lang,
        to_report_employee_dto(JOSE),
        view.timesheet,
        view.schedule,
        RECIFE,
        GENERATED_AT,
        partial=False,
    )


def row_of(document: ExportDocument, day: date) -> dict[str, object]:
    table = document.tables[0]
    row = next(row for row in table.rows if row[0] == day)
    return {column.key: value for column, value in zip(table.columns, row, strict=True)}


async def test_timesheet_header_describes_employee_schedule_and_month() -> None:
    document = timesheet_document(await view_of(ExportScenario(), JOSE, "2026-11"))

    assert document.title == "Espelho de ponto"
    assert dict(document.metadata) == {
        "Funcionário": "José da Conceição",
        "Matrícula": "J-7",
        "Departamento": "Tecnologia",
        "Cargo": "Analista",
        "Mês": "11/2026",
        "Jornada": "08:00–17:00, almoço 60 min, tolerância 10 min, seg–sex",
        "Situação do mês": "Aberto",
        "Gerado em": "24/12/2026 12:00",
    }
    assert document.signature_lines is True
    assert document.notes == ["* Batida criada ou alterada por ajuste aprovado"]


async def test_timesheet_columns_follow_the_specification() -> None:
    document = timesheet_document(await view_of(ExportScenario(), JOSE, "2026-11"))

    assert [(column.label, column.kind) for column in document.tables[0].columns] == [
        ("Data", ColumnKind.DATE),
        ("Dia", ColumnKind.TEXT),
        ("Entrada", ColumnKind.TIME),
        ("Saída almoço", ColumnKind.TIME),
        ("Retorno", ColumnKind.TIME),
        ("Saída", ColumnKind.TIME),
        ("Trabalhado", ColumnKind.DURATION),
        ("Previsto", ColumnKind.DURATION),
        ("Saldo", ColumnKind.DURATION),
        ("Atraso", ColumnKind.DURATION),
        ("Saída antecipada", ColumnKind.DURATION),
        ("Situação", ColumnKind.BADGE),
    ]


@pytest.mark.parametrize(
    ("month", "now", "days"),
    [
        ("2026-12", datetime(2026, 12, 24, 15, 0, tzinfo=RECIFE), 31),
        ("2028-02", datetime(2028, 3, 10, 15, 0, tzinfo=RECIFE), 29),
    ],
)
async def test_timesheet_has_one_row_per_day(month: str, now: datetime, days: int) -> None:
    scenario = ExportScenario(now=now)
    document = timesheet_document(await view_of(scenario, JOSE, month))

    rows = document.tables[0].rows
    assert len(rows) == days
    assert [row[0] for row in rows] == sorted(row[0] for row in rows)
    assert document.row_count == days


async def test_timesheet_rows_show_local_times_marks_and_statuses() -> None:
    document = timesheet_document(await view_of(ExportScenario(), JOSE, "2026-11"))

    adjusted = row_of(document, ADJUSTED_DAY)
    assert adjusted["weekday"] == "Ter"
    assert [adjusted[key] for key in ("entry", "lunchStart", "lunchEnd", "exit")] == [
        "08:00*",
        "12:00",
        "13:00",
        "17:30",
    ]
    assert adjusted["worked"] == 8 * 3600 + 30 * 60
    assert adjusted["balance"] == 30 * 60
    assert adjusted["status"] is None

    early = row_of(document, EARLY_MINUTE_DAY)
    assert early["entry"] == "08:11"

    late = row_of(document, LATE_DAY)
    assert late["late"] == 40 * 60
    assert late["entry"] == "08:40"

    assert row_of(document, INCOMPLETE_DAY)["status"] == "Incompleto"
    assert row_of(document, INCOMPLETE_DAY)["lunchStart"] is None
    assert row_of(document, UNJUSTIFIED_DAY)["status"] == "Falta"
    assert row_of(document, VACATION_DAY)["status"] == "Férias"
    assert row_of(document, HOLIDAY_DAY)["status"] == "Feriado: Consciência Negra"


async def test_timesheet_days_that_do_not_count_have_empty_values() -> None:
    document = timesheet_document(await view_of(ExportScenario(), JOSE, "2026-11"))

    for day in (date(2026, 11, 1), HOLIDAY_DAY, VACATION_DAY):
        row = row_of(document, day)
        assert [row[key] for key in ("expected", "balance", "late", "earlyLeave")] == [None] * 4
        assert row["worked"] is None


async def test_timesheet_totals_match_the_timesheet() -> None:
    view = await view_of(ExportScenario(), JOSE, "2026-11")
    totals = view.timesheet.totals
    table = timesheet_document(view).tables[0]

    assert table.totals == [
        "Total",
        None,
        None,
        None,
        None,
        None,
        totals.worked_seconds,
        totals.expected_seconds,
        totals.balance_seconds,
        totals.late_seconds,
        totals.early_leave_seconds,
        None,
    ]
    assert {item.label: item.value for item in table.summary} == {
        "Previsto": totals.expected_seconds,
        "Trabalhado": totals.worked_seconds,
        "Saldo": totals.balance_seconds,
        "Extras": totals.overtime_seconds,
        "Faltas": totals.unjustified_absence_days,
        "Atraso": totals.late_seconds,
        "Saída antecipada": totals.early_leave_seconds,
        "Incompletos": totals.incomplete_days,
    }
    assert sum(row[6] or 0 for row in table.rows) == totals.worked_seconds


async def test_closed_timesheet_shows_the_closing_date_and_partial_note() -> None:
    scenario = ExportScenario(closed=("2026-11",))
    view = await view_of(scenario, JOSE, "2026-11")
    document = build_timesheet_document(
        ExportLang.EN,
        to_report_employee_dto(JOSE),
        view.timesheet,
        view.schedule,
        RECIFE,
        GENERATED_AT,
        partial=True,
    )

    assert dict(document.metadata)["Month status"] == "Closed on 2026-12-24"
    assert dict(document.metadata)["Schedule"] == (
        "08:00–17:00, lunch 60 min, tolerance 10 min, mon–fri"
    )
    assert document.notes[-1] == "Month in progress: partial values"


async def test_timesheet_content_is_the_same_in_both_languages() -> None:
    view = await view_of(ExportScenario(), JOSE, "2026-11")
    pt = timesheet_document(view, ExportLang.PT)
    en = timesheet_document(view, ExportLang.EN)

    pt_rows, en_rows = pt.tables[0].rows, en.tables[0].rows
    numeric = range(6, 11)
    assert [[row[i] for i in numeric] for row in pt_rows] == [
        [row[i] for i in numeric] for row in en_rows
    ]
    assert [row[0] for row in pt_rows] == [row[0] for row in en_rows]
    assert row_of(en, UNJUSTIFIED_DAY)["status"] == "Absent"
    assert row_of(en, ADJUSTED_DAY)["weekday"] == "Tue"
    assert en.title == "Monthly timesheet"
    assert [column.label for column in en.tables[0].columns][:3] == ["Date", "Day", "Entry"]


async def test_monthly_summary_document() -> None:
    scenario = ExportScenario()
    report = await scenario.monthly().handle(
        MonthlySummaryQuery(month="2026-11", actor=admin_actor())
    )
    document = build_monthly_summary_document(
        ExportLang.PT,
        report,
        ReportFilterSummary(status="active", department="TI", search="ana"),
        None,
        RECIFE,
        GENERATED_AT,
        partial=False,
    )

    table = document.tables[0]
    assert [column.label for column in table.columns] == [
        "Funcionário",
        "E-mail",
        "Previsto",
        "Trabalhado",
        "Saldo",
        "Extras",
        "Faltas",
        "Atraso",
        "Incompletos",
    ]
    assert [row[0] for row in table.rows] == [item.employee.full_name for item in report.items]
    assert table.totals == [
        f"{report.totals.employee_count} funcionário(s)",
        None,
        report.totals.expected_seconds,
        report.totals.worked_seconds,
        report.totals.balance_seconds,
        report.totals.overtime_seconds,
        report.totals.unjustified_absence_days,
        report.totals.late_seconds,
        report.totals.incomplete_days,
    ]
    assert dict(document.metadata) == {
        "Mês": "11/2026",
        "Situação do mês": "Aberto",
        "Filtros": "Departamento: TI | Situação: Ativos | Busca: ana",
        "Gerado em": "24/12/2026 12:00",
    }
    assert document.signature_lines is False


async def test_occurrences_document_counts_each_type() -> None:
    scenario = ExportScenario()
    collected = await scenario.occurrences().collect(
        OccurrencesQuery(
            date_from=date(2026, 11, 1), date_to=date(2026, 11, 30), actor=admin_actor()
        )
    )
    document = build_occurrences_document(
        ExportLang.EN,
        date(2026, 11, 1),
        date(2026, 11, 30),
        collected.items(),
        {str(kind): count for kind, count in collected.summary.items()},
        ReportFilterSummary(types=["Late", "EarlyLeave"], all_types=ALL_TYPES),
        GENERATED_AT,
    )

    table = document.tables[0]
    assert [column.label for column in table.columns] == [
        "Date",
        "Day",
        "Employee",
        "Email",
        "Occurrence",
        "Value",
    ]
    assert len(table.rows) == collected.total
    assert table.totals is None
    assert [(item.label, item.value) for item in table.summary] == [
        ("Absence", collected.summary[OccurrenceType.UNJUSTIFIED_ABSENCE]),
        ("Late arrival", collected.summary[OccurrenceType.LATE]),
        ("Early leave", collected.summary[OccurrenceType.EARLY_LEAVE]),
        ("Incomplete day", collected.summary[OccurrenceType.INCOMPLETE_DAY]),
    ]
    assert dict(document.metadata) == {
        "Period": "2026-11-01 to 2026-11-30",
        "Filters": "Types: Late arrival, Early leave",
        "Generated on": "2026-12-24 12:00",
    }
    assert document.signature_lines is False


async def test_balances_document_has_totals() -> None:
    scenario = ExportScenario()
    report = await scenario.balances().handle(BalancesQuery(actor=admin_actor()))
    document = build_balances_document(ExportLang.PT, report, ReportFilterSummary(), GENERATED_AT)

    table = document.tables[0]
    assert [column.label for column in table.columns] == [
        "Funcionário",
        "E-mail",
        "Saldo",
        "Calculado",
        "Ajustes",
        "Desde",
    ]
    assert all(column.signed for column in table.columns[2:5])
    assert table.totals is not None
    assert table.totals[0] == f"{report.totals.employee_count} funcionário(s)"
    assert table.totals[2] == report.totals.net_seconds
    assert dict(document.metadata)["Filtros"] == "Nenhum"
    assert document.signature_lines is False


async def test_reports_have_same_content_in_both_languages() -> None:
    scenario = ExportScenario()
    report = await scenario.monthly().handle(
        MonthlySummaryQuery(month="2026-11", actor=admin_actor())
    )
    documents = [
        build_monthly_summary_document(
            lang, report, ReportFilterSummary(), None, RECIFE, GENERATED_AT, partial=False
        )
        for lang in ExportLang
    ]

    assert documents[0].tables[0].rows == documents[1].tables[0].rows
    assert documents[0].tables[0].totals[1:] == documents[1].tables[0].totals[1:]
    assert documents[0].title != documents[1].title

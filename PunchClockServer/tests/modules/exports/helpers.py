from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import uuid4

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.exports.application.export_finisher import ExportFinisher
from punch_clock.modules.exports.application.handlers.export_balances_handler import (
    ExportBalancesHandler,
)
from punch_clock.modules.exports.application.handlers.export_monthly_summary_handler import (
    ExportMonthlySummaryHandler,
)
from punch_clock.modules.exports.application.handlers.export_occurrences_handler import (
    ExportOccurrencesHandler,
)
from punch_clock.modules.exports.application.handlers.export_timesheet_handler import (
    ExportTimesheetHandler,
)
from punch_clock.modules.exports.application.ports.occurrences_source import OccurrencesSource
from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    ExportColumn,
    ExportDocument,
    ExportSummaryItem,
    ExportTable,
)
from punch_clock.modules.exports.infrastructure.writers.writer_selector import (
    DocumentWriterSelector,
)
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.domain.user import User
from tests.fakes import (
    FakeAuditLogger,
    FakeUnitOfWork,
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.reports.helpers import (
    ADMIN,
    ANA,
    BRUNO,
    CAIO,
    DORA,
    EVA,
    NOW,
    ReportScenario,
    employee,
    november_punches,
)
from tests.modules.timesheets.helpers import RECIFE, full_day, local_punch

JOSE = replace(
    employee("José da Conceição", "jose@empresa.dev", "Tecnologia", "J-7"),
    job_title="Analista",
)
HOLIDAY_DAY = date(2026, 11, 20)
VACATION_DAY = date(2026, 11, 6)
ADJUSTED_DAY = date(2026, 11, 3)
LATE_DAY = date(2026, 11, 4)
INCOMPLETE_DAY = date(2026, 11, 5)
UNJUSTIFIED_DAY = date(2026, 11, 9)
EARLY_MINUTE_DAY = date(2026, 11, 12)


def jose_punches() -> list[Punch]:
    adjusted = full_day(JOSE.id, ADJUSTED_DAY)
    adjusted[0] = replace(adjusted[0], origin=PunchOrigin.ADJUSTMENT)
    return [
        *adjusted,
        local_punch(JOSE.id, LATE_DAY, PunchType.ENTRY, 8, 40),
        local_punch(JOSE.id, LATE_DAY, PunchType.LUNCH_START, 12),
        local_punch(JOSE.id, LATE_DAY, PunchType.LUNCH_END, 13),
        local_punch(JOSE.id, LATE_DAY, PunchType.EXIT, 17),
        local_punch(JOSE.id, INCOMPLETE_DAY, PunchType.ENTRY, 8),
        local_punch(JOSE.id, EARLY_MINUTE_DAY, PunchType.ENTRY, 8, 11),
        local_punch(JOSE.id, EARLY_MINUTE_DAY, PunchType.LUNCH_START, 12),
        local_punch(JOSE.id, EARLY_MINUTE_DAY, PunchType.LUNCH_END, 13),
        local_punch(JOSE.id, EARLY_MINUTE_DAY, PunchType.EXIT, 17, 11),
    ]


def holiday(day: date, name: str) -> Holiday:
    return Holiday(
        id=uuid4(),
        date=day,
        name=name,
        kind=HolidayKind.NATIONAL,
        created_by=ADMIN.id,
        created_at=NOW,
    )


class ExportScenario(ReportScenario):
    def __init__(
        self,
        users: list[User] | None = None,
        punches: list[Punch] | None = None,
        closed: tuple[str, ...] = (),
        now: datetime = NOW,
    ) -> None:
        super().__init__(
            users if users is not None else [ADMIN, ANA, BRUNO, CAIO, DORA, EVA, JOSE],
            punches if punches is not None else [*november_punches(), *jose_punches()],
            closed,
        )
        self.clock = FixedClock(now)
        self.absences = InMemoryAbsenceRepository(
            [make_absence(JOSE.id, VACATION_DAY, kind=AbsenceKind.VACATION)]
        )
        self.holidays = InMemoryHolidayRepository([holiday(HOLIDAY_DAY, "Consciência Negra")])
        self.audit = FakeAuditLogger()
        self.unit_of_work = FakeUnitOfWork()

    def timesheets(self) -> TimesheetService:
        return TimesheetService(
            self.users,
            self.schedules,
            self.punches,
            self.clock,
            RECIFE,
            self.absences,
            self.holidays,
            self.closed_months,
        )

    def finisher(self) -> ExportFinisher:
        return ExportFinisher(DocumentWriterSelector(), self.audit, self.unit_of_work)

    def export_timesheet(self) -> ExportTimesheetHandler:
        return ExportTimesheetHandler(
            self.timesheets(), self.users, self.clock, RECIFE, self.finisher(), self.team()
        )

    def export_monthly(self) -> ExportMonthlySummaryHandler:
        return ExportMonthlySummaryHandler(
            self.monthly(), self.closed_months, self.clock, RECIFE, self.finisher()
        )

    def export_occurrences(
        self, source: OccurrencesSource | None = None
    ) -> ExportOccurrencesHandler:
        return ExportOccurrencesHandler(
            source or self.occurrences(), self.clock, RECIFE, self.finisher()
        )

    def export_balances(self) -> ExportBalancesHandler:
        return ExportBalancesHandler(self.balances(), self.clock, RECIFE, self.finisher())


def sample_document(rows: int = 3, signature_lines: bool = False) -> ExportDocument:
    return ExportDocument(
        title="Resumo mensal da equipe",
        metadata=[("Mês", "11/2026"), ("Funcionário", '=HYPERLINK("x")')],
        tables=[
            ExportTable(
                sheet_name="Resumo: [nov]/2026 * equipe muito longa de teste",
                columns=[
                    ExportColumn("employee", "Funcionário", ColumnKind.TEXT),
                    ExportColumn("date", "Data", ColumnKind.DATE),
                    ExportColumn("entry", "Entrada", ColumnKind.TIME),
                    ExportColumn("worked", "Trabalhado", ColumnKind.DURATION),
                    ExportColumn("balance", "Saldo", ColumnKind.DURATION, signed=True),
                    ExportColumn("absences", "Faltas", ColumnKind.INTEGER),
                    ExportColumn("status", "Situação", ColumnKind.BADGE),
                ],
                rows=[
                    [
                        f"Funcionário {index:03d}",
                        date(2026, 11, 2),
                        "08:00",
                        29100,
                        -900,
                        index % 3,
                        None,
                    ]
                    for index in range(rows)
                ],
                totals=["Total", None, None, 29100 * rows, -900 * rows, 0, None],
                summary=[ExportSummaryItem("Extras", ColumnKind.DURATION, 2100)],
            )
        ],
        notes=["* Batida criada ou alterada por ajuste aprovado"],
        signature_lines=signature_lines,
    )


def utc(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)

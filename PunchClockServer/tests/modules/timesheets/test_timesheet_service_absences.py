from datetime import date

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.timesheets.application.handlers.get_my_timesheet_handler import (
    GetMyTimesheetHandler,
)
from punch_clock.modules.timesheets.application.queries.get_my_timesheet_query import (
    GetMyTimesheetQuery,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from tests.fakes import (
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.timesheets.helpers import NOW, RECIFE, full_day

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")


def handler(
    punches: InMemoryPunchRepository, absences: InMemoryAbsenceRepository
) -> GetMyTimesheetHandler:
    return GetMyTimesheetHandler(
        TimesheetService(
            InMemoryUserRepository([ANA]),
            InMemoryScheduleRepository(),
            punches,
            FixedClock(NOW),
            RECIFE,
            absences,
        )
    )


async def test_month_loads_absences_once_and_marks_days() -> None:
    punches = InMemoryPunchRepository(full_day(ANA.id, date(2026, 11, 2)))
    vacation = make_absence(ANA.id, date(2026, 10, 28), date(2026, 11, 4))
    absences = InMemoryAbsenceRepository([vacation])

    result = await handler(punches, absences).handle(
        GetMyTimesheetQuery(user_id=ANA.id, month="2026-11")
    )

    days = {day.date: day for day in result.days}
    assert absences.overlap_queries == [(ANA.id, date(2026, 11, 1), date(2026, 11, 30))]
    assert days[date(2026, 11, 3)].absence is not None
    assert days[date(2026, 11, 3)].absence.kind == AbsenceKind.VACATION
    assert days[date(2026, 11, 3)].counts_for_balance is False
    assert days[date(2026, 11, 5)].absence is None
    assert days[date(2026, 11, 5)].is_unjustified_absence is True
    assert result.totals.absence_days == 4
    assert result.totals.unjustified_absence_days == 18


async def test_days_before_the_first_punch_are_not_absences() -> None:
    punches = InMemoryPunchRepository(full_day(ANA.id, date(2026, 11, 26)))
    absences = InMemoryAbsenceRepository()

    result = await handler(punches, absences).handle(
        GetMyTimesheetQuery(user_id=ANA.id, month="2026-11")
    )

    unjustified = [day.date for day in result.days if day.is_unjustified_absence]
    assert unjustified == [date(2026, 11, 27), date(2026, 11, 30)]
    assert result.totals.unjustified_absence_days == 2

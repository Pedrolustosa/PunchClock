from datetime import date

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.timesheets.application.handlers.get_my_timesheet_handler import (
    GetMyTimesheetHandler,
)
from punch_clock.modules.timesheets.application.queries.get_my_timesheet_query import (
    GetMyTimesheetQuery,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.timesheets.domain.month_period import MonthPeriod
from tests.fakes import (
    FixedClock,
    InMemoryAbsenceRepository,
    InMemoryHolidayRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.absences.helpers import make_absence
from tests.modules.holidays.helpers import make_holiday
from tests.modules.timesheets.helpers import NOW, RECIFE, full_day

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")


def service(
    punches: InMemoryPunchRepository,
    holidays: InMemoryHolidayRepository,
    absences: InMemoryAbsenceRepository | None = None,
) -> TimesheetService:
    return TimesheetService(
        InMemoryUserRepository([ANA]),
        InMemoryScheduleRepository(),
        punches,
        FixedClock(NOW),
        RECIFE,
        absences or InMemoryAbsenceRepository(),
        holidays,
    )


async def test_month_loads_holidays_once_and_excuses_the_day() -> None:
    punches = InMemoryPunchRepository(full_day(ANA.id, date(2026, 11, 2)))
    holidays = InMemoryHolidayRepository(
        [
            make_holiday(date(2026, 11, 20), name="Dia da Consciência Negra"),
            make_holiday(date(2026, 12, 25), name="Natal"),
        ]
    )

    result = await GetMyTimesheetHandler(service(punches, holidays)).handle(
        GetMyTimesheetQuery(user_id=ANA.id, month="2026-11")
    )

    day = next(day for day in result.days if day.date == date(2026, 11, 20))
    assert holidays.range_queries == [(date(2026, 11, 1), date(2026, 11, 30))]
    assert day.holiday is not None
    assert day.holiday.name == "Dia da Consciência Negra"
    assert day.holiday.kind == HolidayKind.NATIONAL.value
    assert day.is_unjustified_absence is False
    assert day.counts_for_balance is False
    assert result.totals.holiday_days == 1
    assert result.totals.unjustified_absence_days == 19


async def test_holiday_cancels_compensation_debit_in_hour_bank_totals() -> None:
    punches = InMemoryPunchRepository(full_day(ANA.id, date(2026, 11, 2)))
    compensation = make_absence(ANA.id, date(2026, 11, 20), kind=AbsenceKind.COMPENSATION)
    absences = InMemoryAbsenceRepository([compensation])
    without = await service(punches, InMemoryHolidayRepository(), absences).month_totals(
        ANA.id, MonthPeriod(2026, 11)
    )
    holidays = InMemoryHolidayRepository([make_holiday(date(2026, 11, 20))])

    totals = await service(punches, holidays, absences).month_totals(ANA.id, MonthPeriod(2026, 11))

    assert holidays.range_queries == [(date(2026, 11, 1), date(2026, 11, 30))]
    assert totals.holiday_days == 1
    assert totals.balance_seconds == without.balance_seconds + 28800
    assert totals.absence_days == 1

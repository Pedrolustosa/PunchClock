from datetime import date, time

import pytest

from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.handlers.get_employee_timesheet_handler import (
    GetEmployeeTimesheetHandler,
)
from punch_clock.modules.timesheets.application.handlers.get_my_timesheet_handler import (
    GetMyTimesheetHandler,
)
from punch_clock.modules.timesheets.application.queries.get_employee_timesheet_query import (
    GetEmployeeTimesheetQuery,
)
from punch_clock.modules.timesheets.application.queries.get_my_timesheet_query import (
    GetMyTimesheetQuery,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.timesheets.domain.exceptions import FutureMonthError, InvalidMonthError
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.modules.users.domain.user import User
from tests.fakes import (
    FakeTeamAccess,
    FixedClock,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    admin_actor,
    make_user,
)
from tests.modules.timesheets.helpers import NOW, RECIFE, TODAY, full_day, local_punch

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")
BIA = make_user(email="bia@punchclock.dev", full_name="Bia Lima", is_active=False)


def service(
    punches: InMemoryPunchRepository,
    schedules: InMemoryScheduleRepository | None = None,
    users: list[User] | None = None,
) -> TimesheetService:
    return TimesheetService(
        InMemoryUserRepository(users if users is not None else [ANA, BIA]),
        schedules or InMemoryScheduleRepository(),
        punches,
        FixedClock(NOW),
        RECIFE,
    )


async def test_my_timesheet_uses_the_received_user_id() -> None:
    punches = InMemoryPunchRepository(
        full_day(ANA.id, date(2026, 12, 21)) + full_day(BIA.id, date(2026, 12, 22))
    )
    handler = GetMyTimesheetHandler(service(punches))

    result = await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2026-12"))

    assert result.user_id == ANA.id
    assert result.full_name == "Ana Souza"
    assert result.month == "2026-12"
    assert result.time_zone == "America/Recife"
    assert len(result.days) == 31
    assert [day.date for day in result.days if day.punches] == [date(2026, 12, 21)]
    assert result.totals.days_with_records == 1
    assert result.totals.worked_seconds == 8 * 3600 + 30 * 60
    assert punches.period_queries == [(ANA.id, date(2026, 12, 1), date(2026, 12, 31))]


async def test_missing_month_means_current_month() -> None:
    handler = GetMyTimesheetHandler(service(InMemoryPunchRepository()))

    result = await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month=None))

    assert result.month == "2026-12"
    assert [day.date for day in result.days if day.is_today] == [TODAY]


async def test_past_month_has_no_today_or_future_days() -> None:
    handler = GetMyTimesheetHandler(service(InMemoryPunchRepository()))

    result = await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2026-11"))

    assert len(result.days) == 30
    assert not any(day.is_today or day.is_future for day in result.days)


async def test_future_month_is_rejected_before_loading_punches() -> None:
    punches = InMemoryPunchRepository()
    handler = GetMyTimesheetHandler(service(punches))

    with pytest.raises(FutureMonthError):
        await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2027-01"))

    assert punches.period_queries == []


async def test_invalid_month_is_a_business_error() -> None:
    handler = GetMyTimesheetHandler(service(InMemoryPunchRepository()))

    with pytest.raises(InvalidMonthError):
        await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2026-13"))


async def test_unknown_employee_is_not_found() -> None:
    punches = InMemoryPunchRepository()
    handler = GetEmployeeTimesheetHandler(
        service(punches, users=[]), FakeTeamAccess(InMemoryUserRepository())
    )

    with pytest.raises(UserNotFoundError):
        await handler.handle(
            GetEmployeeTimesheetQuery(user_id=ANA.id, month="2026-12", actor=admin_actor())
        )

    assert punches.period_queries == []


async def test_default_schedule_is_used_without_saved_schedule() -> None:
    handler = GetEmployeeTimesheetHandler(
        service(InMemoryPunchRepository()), FakeTeamAccess(InMemoryUserRepository())
    )

    result = await handler.handle(
        GetEmployeeTimesheetQuery(user_id=ANA.id, month="2026-12", actor=admin_actor())
    )

    work_days = {day.weekday for day in result.days if day.is_work_day}
    assert work_days == {
        Weekday.MONDAY,
        Weekday.TUESDAY,
        Weekday.WEDNESDAY,
        Weekday.THURSDAY,
        Weekday.FRIDAY,
    }


async def test_saved_schedule_is_used() -> None:
    saturdays = WorkSchedule(
        user_id=ANA.id,
        start_time=time(9, 0),
        end_time=time(13, 0),
        lunch_minutes=0,
        tolerance_minutes=0,
        work_days=frozenset({Weekday.SATURDAY}),
    )
    handler = GetEmployeeTimesheetHandler(
        service(InMemoryPunchRepository(), InMemoryScheduleRepository([saturdays])),
        FakeTeamAccess(InMemoryUserRepository()),
    )

    result = await handler.handle(
        GetEmployeeTimesheetQuery(user_id=ANA.id, month="2026-12", actor=admin_actor())
    )

    assert {day.weekday for day in result.days if day.is_work_day} == {Weekday.SATURDAY}


async def test_inactive_employee_timesheet_is_available() -> None:
    punches = InMemoryPunchRepository(full_day(BIA.id, date(2026, 12, 22))[:1])
    handler = GetEmployeeTimesheetHandler(
        service(punches), FakeTeamAccess(InMemoryUserRepository())
    )

    result = await handler.handle(
        GetEmployeeTimesheetQuery(user_id=BIA.id, month="2026-12", actor=admin_actor())
    )

    assert result.user_id == BIA.id
    assert result.totals.incomplete_days == 1


async def test_late_night_punch_is_grouped_by_work_date() -> None:
    late = local_punch(ANA.id, date(2026, 11, 30), PunchType.ENTRY, 23, 30)
    handler = GetMyTimesheetHandler(service(InMemoryPunchRepository([late])))

    november = await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2026-11"))
    december = await handler.handle(GetMyTimesheetQuery(user_id=ANA.id, month="2026-12"))

    assert november.days[-1].punches[0].id == late.id
    assert december.totals.days_with_records == 0

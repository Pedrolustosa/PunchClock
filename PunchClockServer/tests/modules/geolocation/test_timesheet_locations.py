from datetime import date

from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.shared.geolocation import LocationStatus
from tests.fakes import (
    FixedClock,
    InMemoryPunchLocationRepository,
    InMemoryPunchRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.geolocation.helpers import make_location
from tests.modules.timesheets.helpers import NOW, RECIFE, full_day

ANA = make_user(email="ana@punchclock.dev", full_name="Ana Souza")


def service(punches, locations=None) -> TimesheetService:
    return TimesheetService(
        InMemoryUserRepository([ANA]),
        InMemoryScheduleRepository(),
        punches,
        FixedClock(NOW),
        RECIFE,
        locations=locations,
    )


async def test_punches_carry_location_status_and_totals_do_not_change() -> None:
    day_punches = full_day(ANA.id, date(2026, 12, 21))
    punches = InMemoryPunchRepository(day_punches)
    locations = InMemoryPunchLocationRepository(punches=punches)
    await locations.add(make_location(ANA.id, date(2026, 12, 21), punch_id=day_punches[0].id))
    await locations.add(
        make_location(
            ANA.id, date(2026, 12, 21), LocationStatus.OUTSIDE, punch_id=day_punches[3].id
        )
    )

    with_locations = await service(punches, locations).build(ANA.id, "2026-12")
    without = await service(punches).build(ANA.id, "2026-12")

    [day] = [item for item in with_locations.days if item.date == date(2026, 12, 21)]
    assert [(p.location_status, p.location_site_name) for p in day.punches] == [
        (LocationStatus.INSIDE, "Matriz"),
        (LocationStatus.NOT_COLLECTED, None),
        (LocationStatus.NOT_COLLECTED, None),
        (LocationStatus.OUTSIDE, "Matriz"),
    ]
    assert with_locations.totals == without.totals
    assert len(locations.summary_queries) == 1
    assert "latitude" not in str(day.punches[0].model_dump())


async def test_without_reader_all_punches_are_not_collected() -> None:
    punches = InMemoryPunchRepository(full_day(ANA.id, date(2026, 12, 21)))

    result = await service(punches).build(ANA.id, "2026-12")

    statuses = {p.location_status for day in result.days for p in day.punches}
    assert statuses == {LocationStatus.NOT_COLLECTED}


async def test_month_without_punches_skips_the_query() -> None:
    locations = InMemoryPunchLocationRepository()

    await service(InMemoryPunchRepository(), locations).build(ANA.id, "2026-12")

    assert locations.summary_queries == []

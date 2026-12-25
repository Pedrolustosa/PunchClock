from datetime import date

from punch_clock.modules.hour_bank.application.handlers.get_hour_bank_handler import (
    GetHourBankHandler,
)
from punch_clock.modules.hour_bank.application.queries.get_my_hour_bank_query import (
    GetMyHourBankQuery,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from tests.fakes import (
    FakeClosedBalanceReader,
    FakeMonthTotalsProvider,
    FakeTeamAccess,
    FixedClock,
    InMemoryHourBankEntryRepository,
    InMemoryPunchRepository,
    InMemoryUserRepository,
)
from tests.modules.closures.helpers import ADMIN, ANA, BRUNO, NOW
from tests.modules.hour_bank.helpers import make_entry
from tests.modules.timesheets.helpers import RECIFE, full_day

OCTOBER = MonthPeriod.parse("2026-10")
NOVEMBER = MonthPeriod.parse("2026-11")
DECEMBER = MonthPeriod.parse("2026-12")


def handler(
    totals: FakeMonthTotalsProvider,
    reader: FakeClosedBalanceReader,
    entries: InMemoryHourBankEntryRepository | None = None,
) -> GetHourBankHandler:
    punches = InMemoryPunchRepository(
        full_day(ANA.id, date(2026, 10, 5)) + full_day(BRUNO.id, date(2026, 10, 5))
    )
    return GetHourBankHandler(
        users=InMemoryUserRepository([ANA, BRUNO, ADMIN]),
        punches=punches,
        entries=entries or InMemoryHourBankEntryRepository(),
        month_totals=totals,
        clock=FixedClock(NOW),
        time_zone=RECIFE,
        closed_balances=reader,
        team=FakeTeamAccess(InMemoryUserRepository()),
    )


def calculated() -> FakeMonthTotalsProvider:
    return FakeMonthTotalsProvider({OCTOBER: 3600, NOVEMBER: -1800, DECEMBER: 900})


async def test_closed_month_uses_frozen_balance_without_calculating() -> None:
    totals = calculated()
    reader = FakeClosedBalanceReader({(ANA.id, "2026-11"): 7200})

    response = await handler(totals, reader).handle(GetMyHourBankQuery(user_id=ANA.id))

    assert [str(period) for _, period in totals.calls] == ["2026-10", "2026-12"]
    assert [month.balance_seconds for month in response.months] == [3600, 7200, 900]
    assert [month.is_closed for month in response.months] == [False, True, False]
    assert response.balance_seconds == 11700


async def test_manual_entries_still_count_in_closed_month() -> None:
    entries = InMemoryHourBankEntryRepository(
        [make_entry(date(2026, 11, 10), user_id=ANA.id, created_by=ADMIN.id, minutes=30)]
    )
    reader = FakeClosedBalanceReader({(ANA.id, "2026-11"): 7200})

    response = await handler(calculated(), reader, entries).handle(
        GetMyHourBankQuery(user_id=ANA.id)
    )

    assert response.adjustments_seconds == 1800
    assert response.balance_seconds == 11700 + 1800


async def test_user_without_snapshot_in_closed_month_is_calculated() -> None:
    totals = calculated()
    reader = FakeClosedBalanceReader({(ANA.id, "2026-11"): 7200})

    response = await handler(totals, reader).handle(GetMyHourBankQuery(user_id=BRUNO.id))

    assert [str(period) for _, period in totals.calls] == ["2026-10", "2026-11", "2026-12"]
    assert [month.balance_seconds for month in response.months] == [3600, -1800, 900]
    assert [month.is_closed for month in response.months] == [False, True, False]


async def test_without_closures_every_month_is_open() -> None:
    response = await handler(calculated(), FakeClosedBalanceReader()).handle(
        GetMyHourBankQuery(user_id=ANA.id)
    )

    assert all(not month.is_closed for month in response.months)

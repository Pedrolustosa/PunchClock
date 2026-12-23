from datetime import date

from punch_clock.modules.hour_bank.domain.build_hour_bank import build_hour_bank
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from tests.modules.hour_bank.helpers import TODAY, make_entry

OCT = MonthPeriod.parse("2026-10")
NOV = MonthPeriod.parse("2026-11")
DEC = MonthPeriod.parse("2026-12")


def months_of(bank) -> list[str]:
    return [str(month.month) for month in bank.months]


def test_empty_bank() -> None:
    bank = build_hour_bank(None, TODAY, {}, [])

    assert bank.months == ()
    assert bank.balance_seconds == 0
    assert bank.calculated_seconds == 0
    assert bank.adjustments_seconds == 0
    assert bank.since is None


def test_accumulates_from_first_punch_month() -> None:
    bank = build_hour_bank(date(2026, 10, 5), TODAY, {OCT: 3600, NOV: -1800, DEC: 900}, [])

    assert months_of(bank) == ["2026-10", "2026-11", "2026-12"]
    assert [month.cumulative_seconds for month in bank.months] == [3600, 1800, 2700]
    assert bank.balance_seconds == 2700
    assert bank.since == OCT


def test_month_without_data_is_zero_and_keeps_cumulative() -> None:
    bank = build_hour_bank(date(2026, 10, 5), TODAY, {OCT: 3600, DEC: 900}, [])

    november = bank.months[1]
    assert november.calculated_seconds == 0
    assert november.balance_seconds == 0
    assert november.cumulative_seconds == 3600
    assert bank.balance_seconds == 4500


def test_entries_sum_into_adjustments_of_their_month() -> None:
    entries = [
        make_entry(date(2026, 11, 10), EntryKind.CREDIT, minutes=120),
        make_entry(date(2026, 11, 20), EntryKind.DEBIT, minutes=30),
    ]

    bank = build_hour_bank(date(2026, 10, 5), TODAY, {OCT: 3600}, entries)

    november = bank.months[1]
    assert november.adjustments_seconds == 5400
    assert november.balance_seconds == 5400
    assert november.cumulative_seconds == 9000
    assert bank.adjustments_seconds == 5400
    assert bank.balance_seconds == 9000


def test_entry_before_first_punch_extends_start() -> None:
    entries = [make_entry(date(2026, 8, 31), EntryKind.CREDIT, minutes=60)]

    bank = build_hour_bank(date(2026, 10, 5), TODAY, {OCT: 3600}, entries)

    assert months_of(bank) == ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    assert bank.since == MonthPeriod.parse("2026-08")
    assert bank.months[0].cumulative_seconds == 3600
    assert bank.months[1].cumulative_seconds == 3600
    assert bank.balance_seconds == 7200


def test_keeps_negative_balance() -> None:
    entries = [make_entry(date(2026, 12, 1), EntryKind.DEBIT, minutes=60)]

    bank = build_hour_bank(date(2026, 11, 2), TODAY, {NOV: -7200, DEC: 1800}, entries)

    assert bank.calculated_seconds == -5400
    assert bank.adjustments_seconds == -3600
    assert bank.balance_seconds == -9000
    assert bank.balance_seconds == bank.calculated_seconds + bank.adjustments_seconds
    assert bank.months[-1].cumulative_seconds == -9000


def test_only_entries_start_at_entry_month() -> None:
    entries = [make_entry(date(2026, 11, 15), EntryKind.CREDIT, minutes=90)]

    bank = build_hour_bank(None, TODAY, {}, entries)

    assert months_of(bank) == ["2026-11", "2026-12"]
    assert bank.since == NOV
    assert bank.balance_seconds == 5400

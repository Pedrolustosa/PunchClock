from uuid import uuid4

from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.hour_bank_balances import BalanceRow, summarize_balances
from punch_clock.modules.reports.domain.sort_direction import SortDirection


def row(name: str, balance: int) -> BalanceRow:
    return BalanceRow(
        user_id=uuid4(),
        full_name=name,
        balance_seconds=balance,
        calculated_seconds=balance,
        adjustments_seconds=0,
        since="2026-11" if balance else None,
    )


def test_totals_split_positive_and_negative() -> None:
    rows = [row("Ana", 3600), row("Bia", -1800), row("Caio", 0), row("Dora", -600), row("Eva", 60)]

    _, totals = summarize_balances(rows, BalanceSort.NAME, SortDirection.ASC)

    assert totals.positive_seconds == 3660
    assert totals.negative_seconds == -2400
    assert totals.net_seconds == 1260
    assert totals.employee_count == 5


def test_sorts_by_balance_with_name_tiebreak() -> None:
    rows = [row("Dora", 100), row("Caio", -50), row("Bia", 100), row("Ana", 0)]

    ascending, _ = summarize_balances(rows, BalanceSort.BALANCE, SortDirection.ASC)
    descending, _ = summarize_balances(rows, BalanceSort.BALANCE, SortDirection.DESC)

    assert [item.full_name for item in ascending] == ["Caio", "Ana", "Bia", "Dora"]
    assert [item.full_name for item in descending] == ["Bia", "Dora", "Ana", "Caio"]


def test_sorts_by_name_by_default() -> None:
    rows = [row("caio", 1), row("Ana", 2), row("Bia", 3)]

    ordered, _ = summarize_balances(rows, BalanceSort.NAME, SortDirection.DESC)

    assert [item.full_name for item in ordered] == ["caio", "Bia", "Ana"]


def test_empty_list_has_zero_totals() -> None:
    ordered, totals = summarize_balances([], BalanceSort.NAME, SortDirection.ASC)

    assert ordered == []
    assert (totals.positive_seconds, totals.negative_seconds, totals.net_seconds) == (0, 0, 0)
    assert totals.employee_count == 0

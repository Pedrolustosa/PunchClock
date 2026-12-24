from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.reports.domain.balance_sort import BalanceSort
from punch_clock.modules.reports.domain.sort_direction import SortDirection
from punch_clock.modules.reports.domain.sorting import sort_rows


@dataclass(frozen=True, slots=True)
class BalanceRow:
    user_id: UUID
    full_name: str
    balance_seconds: int
    calculated_seconds: int
    adjustments_seconds: int
    since: str | None


@dataclass(frozen=True, slots=True)
class BalanceTotals:
    employee_count: int
    positive_seconds: int
    negative_seconds: int
    net_seconds: int


SORT_KEYS: dict[BalanceSort, Callable[[BalanceRow], object]] = {
    BalanceSort.NAME: lambda row: row.full_name.casefold(),
    BalanceSort.BALANCE: lambda row: row.balance_seconds,
}


def summarize_balances(
    rows: Sequence[BalanceRow], sort_by: BalanceSort, direction: SortDirection
) -> tuple[list[BalanceRow], BalanceTotals]:
    balances = [row.balance_seconds for row in rows]
    totals = BalanceTotals(
        employee_count=len(rows),
        positive_seconds=sum(value for value in balances if value > 0),
        negative_seconds=sum(value for value in balances if value < 0),
        net_seconds=sum(balances),
    )
    return sort_rows(rows, SORT_KEYS[sort_by], direction), totals

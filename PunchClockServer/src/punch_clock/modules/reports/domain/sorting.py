from collections.abc import Callable, Sequence
from typing import Any, Protocol
from uuid import UUID

from punch_clock.modules.reports.domain.sort_direction import SortDirection


class NamedRow(Protocol):
    @property
    def user_id(self) -> UUID: ...

    @property
    def full_name(self) -> str: ...


def sort_rows[RowT: NamedRow](
    rows: Sequence[RowT], key: Callable[[RowT], Any], direction: SortDirection
) -> list[RowT]:
    by_name = sorted(rows, key=lambda row: (row.full_name.casefold(), str(row.user_id)))
    return sorted(by_name, key=key, reverse=direction == SortDirection.DESC)

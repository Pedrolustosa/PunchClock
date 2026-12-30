from collections.abc import Collection, Sequence
from typing import Protocol
from uuid import UUID


class ClosedBalanceReader(Protocol):
    async def get_closed_balances_for_users(
        self, user_ids: Collection[UUID], months: Sequence[str]
    ) -> dict[UUID, dict[str, int]]: ...

    async def closed_months(self, months: Sequence[str]) -> set[str]: ...

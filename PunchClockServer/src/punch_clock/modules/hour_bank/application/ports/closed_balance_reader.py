from collections.abc import Sequence
from typing import Protocol
from uuid import UUID


class ClosedBalanceReader(Protocol):
    async def get_closed_balances(self, user_id: UUID, months: Sequence[str]) -> dict[str, int]: ...

    async def closed_months(self, months: Sequence[str]) -> set[str]: ...

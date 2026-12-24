from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.closures.infrastructure.models import (
    MonthClosureModel,
    MonthSnapshotModel,
)


class ClosedBalanceReaderImpl:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_closed_balances(self, user_id: UUID, months: Sequence[str]) -> dict[str, int]:
        if not months:
            return {}
        rows = await self._session.execute(
            select(MonthClosureModel.month, MonthSnapshotModel.balance_seconds)
            .join(MonthSnapshotModel, MonthSnapshotModel.closure_id == MonthClosureModel.id)
            .where(MonthClosureModel.month.in_(list(months)), MonthSnapshotModel.user_id == user_id)
        )
        return {month: balance for month, balance in rows.tuples()}

    async def closed_months(self, months: Sequence[str]) -> set[str]:
        if not months:
            return set()
        result = await self._session.scalars(
            select(MonthClosureModel.month).where(MonthClosureModel.month.in_(list(months)))
        )
        return set(result)

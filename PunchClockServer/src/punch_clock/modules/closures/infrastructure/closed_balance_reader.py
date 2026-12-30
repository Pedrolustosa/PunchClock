from collections import defaultdict
from collections.abc import Collection, Sequence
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

    async def get_closed_balances_for_users(
        self, user_ids: Collection[UUID], months: Sequence[str]
    ) -> dict[UUID, dict[str, int]]:
        if not user_ids or not months:
            return {}
        rows = await self._session.execute(
            select(
                MonthSnapshotModel.user_id,
                MonthClosureModel.month,
                MonthSnapshotModel.balance_seconds,
            )
            .join(MonthSnapshotModel, MonthSnapshotModel.closure_id == MonthClosureModel.id)
            .where(
                MonthClosureModel.month.in_(list(months)),
                MonthSnapshotModel.user_id.in_(list(user_ids)),
            )
        )
        balances: defaultdict[UUID, dict[str, int]] = defaultdict(dict)
        for user_id, month, balance in rows:
            balances[user_id][month] = balance
        return dict(balances)

    async def closed_months(self, months: Sequence[str]) -> set[str]:
        if not months:
            return set()
        result = await self._session.scalars(
            select(MonthClosureModel.month).where(MonthClosureModel.month.in_(list(months)))
        )
        return set(result)

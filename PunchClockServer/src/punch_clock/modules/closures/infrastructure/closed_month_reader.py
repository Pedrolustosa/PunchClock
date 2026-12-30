from collections.abc import Collection
from uuid import UUID

from sqlalchemy import Uuid, column, select, table
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.closures.infrastructure.closure_repository import to_work_days
from punch_clock.modules.closures.infrastructure.models import (
    MonthClosureModel,
    MonthSnapshotModel,
)
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosureInfo,
    ScheduleSnapshot,
)

users_table = table("users", column("id", Uuid()), column("full_name"))


class ClosedMonthReaderImpl:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_closure(self, month: str) -> ClosureInfo | None:
        row = (
            await self._session.execute(
                select(MonthClosureModel.closed_at, users_table.c.full_name)
                .outerjoin(users_table, users_table.c.id == MonthClosureModel.closed_by)
                .where(MonthClosureModel.month == month)
            )
        ).first()
        if row is None:
            return None
        closed_at, full_name = row
        return ClosureInfo(closed_at=closed_at, closed_by_name=full_name or "")

    async def get_schedule_snapshots(
        self, user_ids: Collection[UUID], months: Collection[str]
    ) -> dict[tuple[UUID, str], ScheduleSnapshot]:
        if not user_ids or not months:
            return {}
        rows = await self._session.execute(
            select(MonthClosureModel.month, MonthSnapshotModel)
            .join(MonthClosureModel, MonthClosureModel.id == MonthSnapshotModel.closure_id)
            .where(
                MonthClosureModel.month.in_(list(months)),
                MonthSnapshotModel.user_id.in_(list(user_ids)),
            )
        )
        return {
            (model.user_id, month): ScheduleSnapshot(
                start_time=model.start_time,
                end_time=model.end_time,
                lunch_minutes=model.lunch_minutes,
                tolerance_minutes=model.tolerance_minutes,
                work_days=to_work_days(model.work_days),
            )
            for month, model in rows
        }

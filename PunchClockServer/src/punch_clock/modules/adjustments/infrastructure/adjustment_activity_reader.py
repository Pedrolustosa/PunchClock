from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.shared.personal_data import UserActivity, month_key


class SqlAlchemyAdjustmentActivityReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def activity(self, user_id: UUID) -> UserActivity:
        rows = list(
            await self._session.execute(
                select(
                    AdjustmentRequestModel.work_date,
                    AdjustmentRequestModel.created_at,
                    AdjustmentRequestModel.status,
                ).where(AdjustmentRequestModel.user_id == user_id)
            )
        )
        dates = [day for day, _, _ in rows] + [created.date() for _, created, _ in rows]
        return UserActivity(
            last_activity=max(dates, default=None),
            months=frozenset(month_key(day) for day, _, _ in rows),
            has_pending_adjustments=any(
                status == AdjustmentStatus.PENDING.value for _, _, status in rows
            ),
        )

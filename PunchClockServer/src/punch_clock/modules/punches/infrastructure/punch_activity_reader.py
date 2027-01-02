from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.punches.infrastructure.models import PunchModel
from punch_clock.shared.personal_data import UserActivity, month_key


class SqlAlchemyPunchActivityReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def activity(self, user_id: UUID) -> UserActivity:
        days = set(
            await self._session.scalars(
                select(PunchModel.work_date).where(PunchModel.user_id == user_id).distinct()
            )
        )
        return UserActivity(
            last_activity=max(days) if days else None,
            months=frozenset(month_key(day) for day in days),
        )

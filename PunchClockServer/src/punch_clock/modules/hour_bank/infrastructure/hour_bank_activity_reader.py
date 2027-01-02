from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.hour_bank.infrastructure.models import HourBankEntryModel
from punch_clock.shared.personal_data import UserActivity, month_key


class SqlAlchemyHourBankActivityReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def activity(self, user_id: UUID) -> UserActivity:
        rows = list(
            await self._session.execute(
                select(HourBankEntryModel.work_date, HourBankEntryModel.created_at).where(
                    HourBankEntryModel.user_id == user_id
                )
            )
        )
        dates = [day for day, _ in rows] + [created.date() for _, created in rows]
        return UserActivity(
            last_activity=max(dates, default=None),
            months=frozenset(month_key(day) for day, _ in rows),
        )

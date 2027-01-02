from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.absences.infrastructure.models import AbsenceModel
from punch_clock.shared.personal_data import UserActivity, months_between


class SqlAlchemyAbsenceActivityReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def activity(self, user_id: UUID) -> UserActivity:
        periods = list(
            await self._session.execute(
                select(AbsenceModel.start_date, AbsenceModel.end_date).where(
                    AbsenceModel.user_id == user_id
                )
            )
        )
        months: set[str] = set()
        for start, end in periods:
            months |= months_between(start, end)
        return UserActivity(
            last_activity=max((end for _, end in periods), default=None),
            months=frozenset(months),
        )

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.punches.infrastructure.models import PunchModel
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository


class SqlAlchemyPunchCorrector:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self, user_id: UUID, work_date: date, punch_type: PunchType, punched_at: datetime
    ) -> Punch:
        punch = Punch(
            id=uuid4(),
            user_id=user_id,
            type=punch_type,
            punched_at=punched_at,
            work_date=work_date,
            origin=PunchOrigin.ADJUSTMENT,
        )
        await SqlAlchemyPunchRepository(self._session).add(punch)
        return punch

    async def change_time(self, punch_id: UUID, punched_at: datetime) -> None:
        await self._session.execute(
            update(PunchModel)
            .where(PunchModel.id == punch_id)
            .values(punched_at=punched_at, origin=PunchOrigin.ADJUSTMENT.value)
        )

    async def remove(self, punch_id: UUID) -> None:
        await self._session.execute(delete(PunchModel).where(PunchModel.id == punch_id))

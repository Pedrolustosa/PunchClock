from collections.abc import Collection
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.punches.domain.exceptions import PunchAlreadyRegisteredError
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.punches.infrastructure.models import PunchModel


def to_entity(model: PunchModel) -> Punch:
    return Punch(
        id=model.id,
        user_id=model.user_id,
        type=PunchType(model.type),
        punched_at=model.punched_at,
        work_date=model.work_date,
        origin=PunchOrigin(model.origin),
    )


class SqlAlchemyPunchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, punch: Punch) -> None:
        model = PunchModel(
            id=punch.id,
            user_id=punch.user_id,
            type=punch.type.value,
            punched_at=punch.punched_at,
            work_date=punch.work_date,
            origin=punch.origin.value,
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError as error:
            raise PunchAlreadyRegisteredError() from error

    async def get_by_id(self, punch_id: UUID) -> Punch | None:
        model = await self._session.get(PunchModel, punch_id)
        return to_entity(model) if model else None

    async def list_by_ids(self, punch_ids: Collection[UUID]) -> list[Punch]:
        if not punch_ids:
            return []
        result = await self._session.execute(
            select(PunchModel).where(PunchModel.id.in_(list(punch_ids)))
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_by_user_and_date(self, user_id: UUID, work_date: date) -> list[Punch]:
        result = await self._session.execute(
            select(PunchModel)
            .where(PunchModel.user_id == user_id, PunchModel.work_date == work_date)
            .order_by(PunchModel.punched_at)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_by_user_and_period(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[Punch]:
        result = await self._session.execute(
            select(PunchModel)
            .where(
                PunchModel.user_id == user_id,
                PunchModel.work_date >= start_date,
                PunchModel.work_date <= end_date,
            )
            .order_by(PunchModel.punched_at)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_by_users_and_period(
        self, user_ids: Collection[UUID], start_date: date, end_date: date
    ) -> list[Punch]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(PunchModel)
            .where(
                PunchModel.user_id.in_(list(user_ids)),
                PunchModel.work_date >= start_date,
                PunchModel.work_date <= end_date,
            )
            .order_by(PunchModel.punched_at)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_by_date_for_users(
        self, work_date: date, user_ids: Collection[UUID]
    ) -> list[Punch]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(PunchModel)
            .where(PunchModel.work_date == work_date, PunchModel.user_id.in_(list(user_ids)))
            .order_by(PunchModel.punched_at)
        )
        return [to_entity(model) for model in result.scalars()]

    async def get_first_work_date(self, user_id: UUID) -> date | None:
        result = await self._session.execute(
            select(func.min(PunchModel.work_date)).where(PunchModel.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_first_work_dates(self) -> dict[UUID, date]:
        result = await self._session.execute(
            select(PunchModel.user_id, func.min(PunchModel.work_date)).group_by(PunchModel.user_id)
        )
        return {user_id: first for user_id, first in result.tuples()}

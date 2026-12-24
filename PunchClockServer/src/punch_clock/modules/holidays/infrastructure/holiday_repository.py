from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.holidays.infrastructure.models import HolidayModel


def to_entity(model: HolidayModel) -> Holiday:
    return Holiday(
        id=model.id,
        date=model.date,
        name=model.name,
        kind=HolidayKind(model.kind),
        created_by=model.created_by,
        created_at=model.created_at,
    )


def to_model(holiday: Holiday) -> HolidayModel:
    return HolidayModel(
        id=holiday.id,
        date=holiday.date,
        name=holiday.name,
        kind=holiday.kind.value,
        created_by=holiday.created_by,
        created_at=holiday.created_at,
    )


class SqlAlchemyHolidayRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, holiday: Holiday) -> None:
        self._session.add(to_model(holiday))
        await self._session.flush()

    async def add_many(self, holidays: Sequence[Holiday]) -> None:
        self._session.add_all([to_model(holiday) for holiday in holidays])
        await self._session.flush()

    async def get_by_id(self, holiday_id: UUID) -> Holiday | None:
        model = await self._session.get(HolidayModel, holiday_id)
        return to_entity(model) if model else None

    async def delete(self, holiday: Holiday) -> None:
        await self._session.execute(delete(HolidayModel).where(HolidayModel.id == holiday.id))

    async def exists_on(self, day: date) -> bool:
        return bool(await self._session.scalar(select(exists().where(HolidayModel.date == day))))

    async def existing_dates(self, start: date, end: date) -> set[date]:
        result = await self._session.scalars(
            select(HolidayModel.date).where(HolidayModel.date >= start, HolidayModel.date <= end)
        )
        return set(result)

    async def list_between(self, start: date, end: date) -> list[Holiday]:
        result = await self._session.scalars(
            select(HolidayModel)
            .where(HolidayModel.date >= start, HolidayModel.date <= end)
            .order_by(HolidayModel.date)
        )
        return [to_entity(model) for model in result]

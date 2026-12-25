from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.schedules.domain.weekday import Weekday
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.schedules.infrastructure.models import WorkScheduleModel

WORK_DAYS_SEPARATOR = ","


def to_work_days_text(work_days: frozenset[Weekday]) -> str:
    return WORK_DAYS_SEPARATOR.join(day.value for day in Weekday if day in work_days)


def to_work_days(text: str) -> frozenset[Weekday]:
    return frozenset(Weekday(name) for name in text.split(WORK_DAYS_SEPARATOR) if name)


def to_entity(model: WorkScheduleModel) -> WorkSchedule:
    return WorkSchedule(
        user_id=model.user_id,
        start_time=model.start_time,
        end_time=model.end_time,
        lunch_minutes=model.lunch_minutes,
        tolerance_minutes=model.tolerance_minutes,
        work_days=to_work_days(model.work_days),
        updated_at=model.updated_at,
    )


class SqlAlchemyScheduleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_user_id(self, user_id: UUID) -> WorkSchedule | None:
        model = await self._session.get(WorkScheduleModel, user_id)
        return to_entity(model) if model else None

    async def list_all(self) -> list[WorkSchedule]:
        result = await self._session.execute(select(WorkScheduleModel))
        return [to_entity(model) for model in result.scalars()]

    async def list_by_user_ids(self, user_ids: Collection[UUID]) -> list[WorkSchedule]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(WorkScheduleModel).where(WorkScheduleModel.user_id.in_(list(user_ids)))
        )
        return [to_entity(model) for model in result.scalars()]

    async def save(self, schedule: WorkSchedule) -> None:
        if schedule.updated_at is None:
            raise ValueError("A saved schedule requires updated_at.")
        model = await self._session.get(WorkScheduleModel, schedule.user_id)
        if model is None:
            model = WorkScheduleModel(user_id=schedule.user_id)
            self._session.add(model)
        model.start_time = schedule.start_time
        model.end_time = schedule.end_time
        model.lunch_minutes = schedule.lunch_minutes
        model.tolerance_minutes = schedule.tolerance_minutes
        model.work_days = to_work_days_text(schedule.work_days)
        model.updated_at = schedule.updated_at
        await self._session.flush()

from collections.abc import Collection
from dataclasses import replace
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.schedules.domain.default_schedule import default_schedule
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
        effective_from=model.effective_from,
    )


class SqlAlchemyScheduleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_versions(self, user_id: UUID) -> list[WorkSchedule]:
        return await self.list_versions_for_users([user_id])

    async def list_versions_for_users(self, user_ids: Collection[UUID]) -> list[WorkSchedule]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(WorkScheduleModel)
            .where(WorkScheduleModel.user_id.in_(list(user_ids)))
            .order_by(WorkScheduleModel.user_id, WorkScheduleModel.effective_from)
        )
        return [to_entity(model) for model in result.scalars()]

    async def get_version(self, user_id: UUID, effective_from: date) -> WorkSchedule | None:
        model = await self._session.get(WorkScheduleModel, (user_id, effective_from))
        return to_entity(model) if model else None

    async def upsert_version(self, schedule: WorkSchedule) -> None:
        if schedule.updated_at is None:
            raise ValueError("A saved schedule requires updated_at.")
        model = await self._session.get(
            WorkScheduleModel, (schedule.user_id, schedule.effective_from)
        )
        if model is None:
            model = WorkScheduleModel(
                user_id=schedule.user_id, effective_from=schedule.effective_from
            )
            self._session.add(model)
        model.start_time = schedule.start_time
        model.end_time = schedule.end_time
        model.lunch_minutes = schedule.lunch_minutes
        model.tolerance_minutes = schedule.tolerance_minutes
        model.work_days = to_work_days_text(schedule.work_days)
        model.updated_at = schedule.updated_at
        await self._session.flush()

    async def ensure_base_version(self, user_id: UUID, updated_at: datetime) -> bool:
        existing = await self._session.scalar(
            select(func.count()).where(WorkScheduleModel.user_id == user_id)
        )
        if existing:
            return False
        await self.upsert_version(replace(default_schedule(user_id), updated_at=updated_at))
        return True

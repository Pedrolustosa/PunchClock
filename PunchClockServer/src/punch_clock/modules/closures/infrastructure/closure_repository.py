from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.month_snapshot import MonthSnapshot
from punch_clock.modules.closures.infrastructure.models import (
    MonthClosureModel,
    MonthSnapshotModel,
    MonthSnapshotScheduleModel,
)
from punch_clock.modules.schedules.application.work_schedule import Weekday

WORK_DAYS_SEPARATOR = ","


def to_work_days_text(work_days: frozenset[Weekday]) -> str:
    return WORK_DAYS_SEPARATOR.join(day.value for day in Weekday if day in work_days)


def to_work_days(text: str) -> frozenset[Weekday]:
    return frozenset(Weekday(name) for name in text.split(WORK_DAYS_SEPARATOR) if name)


def to_closure(model: MonthClosureModel) -> MonthClosure:
    return MonthClosure(
        id=model.id, month=model.month, closed_by=model.closed_by, closed_at=model.closed_at
    )


def to_snapshot(model: MonthSnapshotModel) -> MonthSnapshot:
    return MonthSnapshot(
        id=model.id,
        closure_id=model.closure_id,
        user_id=model.user_id,
        expected_seconds=model.expected_seconds,
        worked_seconds=model.worked_seconds,
        balance_seconds=model.balance_seconds,
        overtime_seconds=model.overtime_seconds,
        deficit_seconds=model.deficit_seconds,
        late_seconds=model.late_seconds,
        early_leave_seconds=model.early_leave_seconds,
        counted_days=model.counted_days,
        days_with_records=model.days_with_records,
        incomplete_days=model.incomplete_days,
        absence_days=model.absence_days,
        unjustified_absence_days=model.unjustified_absence_days,
        holiday_days=model.holiday_days,
        start_time=model.start_time,
        end_time=model.end_time,
        lunch_minutes=model.lunch_minutes,
        tolerance_minutes=model.tolerance_minutes,
        work_days=to_work_days(model.work_days),
    )


def to_schedule_change_models(snapshot: MonthSnapshot) -> list[MonthSnapshotScheduleModel]:
    return [
        MonthSnapshotScheduleModel(
            snapshot_id=snapshot.id,
            effective_from=change.effective_from,
            start_time=change.start_time,
            end_time=change.end_time,
            lunch_minutes=change.lunch_minutes,
            tolerance_minutes=change.tolerance_minutes,
            work_days=to_work_days_text(change.work_days),
        )
        for change in snapshot.schedule_changes
    ]


def to_snapshot_model(snapshot: MonthSnapshot) -> MonthSnapshotModel:
    return MonthSnapshotModel(
        id=snapshot.id,
        closure_id=snapshot.closure_id,
        user_id=snapshot.user_id,
        expected_seconds=snapshot.expected_seconds,
        worked_seconds=snapshot.worked_seconds,
        balance_seconds=snapshot.balance_seconds,
        overtime_seconds=snapshot.overtime_seconds,
        deficit_seconds=snapshot.deficit_seconds,
        late_seconds=snapshot.late_seconds,
        early_leave_seconds=snapshot.early_leave_seconds,
        counted_days=snapshot.counted_days,
        days_with_records=snapshot.days_with_records,
        incomplete_days=snapshot.incomplete_days,
        absence_days=snapshot.absence_days,
        unjustified_absence_days=snapshot.unjustified_absence_days,
        holiday_days=snapshot.holiday_days,
        start_time=snapshot.start_time,
        end_time=snapshot.end_time,
        lunch_minutes=snapshot.lunch_minutes,
        tolerance_minutes=snapshot.tolerance_minutes,
        work_days=to_work_days_text(snapshot.work_days),
    )


class SqlAlchemyClosureRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, closure: MonthClosure, snapshots: Sequence[MonthSnapshot]) -> None:
        self._session.add(
            MonthClosureModel(
                id=closure.id,
                month=closure.month,
                closed_by=closure.closed_by,
                closed_at=closure.closed_at,
            )
        )
        await self._session.flush()
        self._session.add_all([to_snapshot_model(snapshot) for snapshot in snapshots])
        await self._session.flush()
        changes = [model for snapshot in snapshots for model in to_schedule_change_models(snapshot)]
        if changes:
            self._session.add_all(changes)
            await self._session.flush()

    async def get_by_month(self, month: str) -> MonthClosure | None:
        model = await self._session.scalar(
            select(MonthClosureModel).where(MonthClosureModel.month == month)
        )
        return to_closure(model) if model else None

    async def list_all(self) -> list[MonthClosure]:
        models = await self._session.scalars(
            select(MonthClosureModel).order_by(MonthClosureModel.month.desc())
        )
        return [to_closure(model) for model in models]

    async def list_snapshots(self, closure_id: UUID) -> list[MonthSnapshot]:
        models = await self._session.scalars(
            select(MonthSnapshotModel).where(MonthSnapshotModel.closure_id == closure_id)
        )
        return [to_snapshot(model) for model in models]

    async def delete(self, closure: MonthClosure) -> None:
        await self._session.execute(
            delete(MonthSnapshotScheduleModel).where(
                MonthSnapshotScheduleModel.snapshot_id.in_(
                    select(MonthSnapshotModel.id).where(MonthSnapshotModel.closure_id == closure.id)
                )
            )
        )
        await self._session.execute(
            delete(MonthSnapshotModel).where(MonthSnapshotModel.closure_id == closure.id)
        )
        await self._session.execute(
            delete(MonthClosureModel).where(MonthClosureModel.id == closure.id)
        )

    async def count_snapshots(self, closure_ids: Collection[UUID]) -> dict[UUID, int]:
        if not closure_ids:
            return {}
        rows = await self._session.execute(
            select(MonthSnapshotModel.closure_id, func.count())
            .where(MonthSnapshotModel.closure_id.in_(list(closure_ids)))
            .group_by(MonthSnapshotModel.closure_id)
        )
        return {closure_id: count for closure_id, count in rows}

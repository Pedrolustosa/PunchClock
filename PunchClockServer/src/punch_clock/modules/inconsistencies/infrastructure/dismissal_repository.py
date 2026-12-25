from collections.abc import Collection
from datetime import date
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.infrastructure.models import InconsistencyDismissalModel


def to_entity(model: InconsistencyDismissalModel) -> Dismissal:
    return Dismissal(
        id=model.id,
        user_id=model.user_id,
        work_date=model.work_date,
        code=InconsistencyCode(model.code),
        note=model.note,
        dismissed_by_id=model.dismissed_by_id,
        dismissed_by_name=model.dismissed_by_name,
        dismissed_at=model.dismissed_at,
    )


class SqlAlchemyDismissalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, dismissal: Dismissal) -> None:
        self._session.add(
            InconsistencyDismissalModel(
                id=dismissal.id,
                user_id=dismissal.user_id,
                work_date=dismissal.work_date,
                code=dismissal.code.value,
                note=dismissal.note,
                dismissed_by_id=dismissal.dismissed_by_id,
                dismissed_by_name=dismissal.dismissed_by_name,
                dismissed_at=dismissal.dismissed_at,
            )
        )
        await self._session.flush()

    async def remove(self, dismissal: Dismissal) -> None:
        await self._session.execute(
            delete(InconsistencyDismissalModel).where(
                InconsistencyDismissalModel.id == dismissal.id
            )
        )

    async def get(
        self, user_id: UUID, work_date: date, code: InconsistencyCode
    ) -> Dismissal | None:
        model = await self._session.scalar(
            select(InconsistencyDismissalModel).where(
                InconsistencyDismissalModel.user_id == user_id,
                InconsistencyDismissalModel.work_date == work_date,
                InconsistencyDismissalModel.code == code.value,
            )
        )
        return to_entity(model) if model else None

    async def list_for(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> list[Dismissal]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(InconsistencyDismissalModel).where(
                InconsistencyDismissalModel.user_id.in_(list(user_ids)),
                InconsistencyDismissalModel.work_date >= date_from,
                InconsistencyDismissalModel.work_date <= date_to,
            )
        )
        return [to_entity(model) for model in result.scalars()]

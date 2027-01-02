from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.inconsistencies.infrastructure.models import InconsistencyDismissalModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "inconsistency_dismissals"


class SqlAlchemyDismissalEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        notes = await self._session.execute(
            update(InconsistencyDismissalModel)
            .where(
                InconsistencyDismissalModel.user_id == user_id,
                InconsistencyDismissalModel.note.is_not(None),
            )
            .values(note=None)
            .execution_options(synchronize_session=False)
        )
        names = await self._session.execute(
            update(InconsistencyDismissalModel)
            .where(
                InconsistencyDismissalModel.dismissed_by_id == user_id,
                InconsistencyDismissalModel.dismissed_by_name != anonymized_name,
            )
            .values(dismissed_by_name=anonymized_name)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, (notes.rowcount or 0) + (names.rowcount or 0))

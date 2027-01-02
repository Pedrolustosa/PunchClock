from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.absences.infrastructure.models import AbsenceModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "absences"


class SqlAlchemyAbsenceEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        result = await self._session.execute(
            update(AbsenceModel)
            .where(AbsenceModel.user_id == user_id, AbsenceModel.note.is_not(None))
            .values(note=None)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)

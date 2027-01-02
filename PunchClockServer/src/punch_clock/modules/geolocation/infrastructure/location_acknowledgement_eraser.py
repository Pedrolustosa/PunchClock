from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.infrastructure.models import LocationAcknowledgementModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "location_acknowledgements"


class SqlAlchemyLocationAcknowledgementEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        result = await self._session.execute(
            delete(LocationAcknowledgementModel)
            .where(LocationAcknowledgementModel.user_id == user_id)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)

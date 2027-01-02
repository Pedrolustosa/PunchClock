from uuid import UUID

from sqlalchemy import or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.infrastructure.models import PunchLocationModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "punch_locations"


class SqlAlchemyPunchLocationEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        result = await self._session.execute(
            update(PunchLocationModel)
            .where(
                PunchLocationModel.user_id == user_id,
                or_(
                    PunchLocationModel.latitude.is_not(None),
                    PunchLocationModel.longitude.is_not(None),
                    PunchLocationModel.accuracy_meters.is_not(None),
                ),
            )
            .values(latitude=None, longitude=None, accuracy_meters=None)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.infrastructure.models import LocationAcknowledgementModel


class SqlAlchemyAcknowledgementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_version(self, user_id: UUID) -> int | None:
        model = await self._session.get(LocationAcknowledgementModel, user_id)
        return model.notice_version if model else None

    async def upsert(self, user_id: UUID, version: int, at: datetime) -> None:
        model = await self._session.get(LocationAcknowledgementModel, user_id)
        if model is None:
            self._session.add(
                LocationAcknowledgementModel(
                    user_id=user_id, notice_version=version, acknowledged_at=at
                )
            )
        else:
            model.notice_version = version
            model.acknowledged_at = at
        await self._session.flush()

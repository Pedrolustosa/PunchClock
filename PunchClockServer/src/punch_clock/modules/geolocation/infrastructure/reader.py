from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.infrastructure.models import PunchLocationModel
from punch_clock.shared.geolocation import LocationStatus, LocationSummary


async def load_summaries(
    session: AsyncSession, punch_ids: Collection[UUID]
) -> dict[UUID, LocationSummary]:
    if not punch_ids:
        return {}
    rows = await session.execute(
        select(
            PunchLocationModel.punch_id, PunchLocationModel.status, PunchLocationModel.site_name
        ).where(PunchLocationModel.punch_id.in_(list(punch_ids)))
    )
    return {
        punch_id: LocationSummary(status=LocationStatus(status), site_name=site_name)
        for punch_id, status, site_name in rows
    }


class SqlAlchemyPunchLocationReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_punches(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]:
        return await load_summaries(self._session, punch_ids)

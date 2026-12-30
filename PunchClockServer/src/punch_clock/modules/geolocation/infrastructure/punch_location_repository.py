from collections.abc import Collection
from datetime import date
from uuid import UUID

from sqlalchemy import Uuid, column, func, select, table, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import String

from punch_clock.core.database import UtcDateTime
from punch_clock.modules.geolocation.domain.punch_location import (
    PunchLocation,
    PunchLocationRecord,
)
from punch_clock.modules.geolocation.infrastructure.models import PunchLocationModel
from punch_clock.modules.geolocation.infrastructure.reader import load_summaries
from punch_clock.shared.geolocation import LocationStatus, LocationSummary

punches_table = table(
    "punches",
    column("id", Uuid()),
    column("type", String()),
    column("punched_at", UtcDateTime()),
)


def to_entity(model: PunchLocationModel) -> PunchLocation:
    return PunchLocation(
        punch_id=model.punch_id,
        user_id=model.user_id,
        work_date=model.work_date,
        status=LocationStatus(model.status),
        site_id=model.site_id,
        site_name=model.site_name,
        distance_meters=model.distance_meters,
        accuracy_meters=model.accuracy_meters,
        latitude=model.latitude,
        longitude=model.longitude,
    )


class SqlAlchemyPunchLocationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, location: PunchLocation) -> None:
        self._session.add(
            PunchLocationModel(
                punch_id=location.punch_id,
                user_id=location.user_id,
                work_date=location.work_date,
                status=location.status.value,
                site_id=location.site_id,
                site_name=location.site_name,
                distance_meters=location.distance_meters,
                accuracy_meters=location.accuracy_meters,
                latitude=location.latitude,
                longitude=location.longitude,
            )
        )
        await self._session.flush()

    async def get_summaries(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]:
        return await load_summaries(self._session, punch_ids)

    async def search(
        self,
        user_ids: Collection[UUID],
        from_: date,
        to: date,
        status: LocationStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PunchLocationRecord], int]:
        if not user_ids:
            return [], 0
        conditions = [
            PunchLocationModel.user_id.in_(list(user_ids)),
            PunchLocationModel.work_date >= from_,
            PunchLocationModel.work_date <= to,
        ]
        if status is not None:
            conditions.append(PunchLocationModel.status == status.value)
        total = await self._session.scalar(
            select(func.count()).select_from(PunchLocationModel).where(*conditions)
        )
        statement = (
            select(PunchLocationModel, punches_table.c.type, punches_table.c.punched_at)
            .join(punches_table, punches_table.c.id == PunchLocationModel.punch_id)
            .where(*conditions)
            .order_by(punches_table.c.punched_at.desc(), PunchLocationModel.punch_id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = await self._session.execute(statement)
        return [
            PunchLocationRecord(location=to_entity(model), punch_type=kind, punched_at=punched_at)
            for model, kind, punched_at in rows
        ], total or 0

    async def purge_coordinates(self, before_date: date) -> int:
        result = await self._session.execute(
            update(PunchLocationModel)
            .where(
                PunchLocationModel.work_date < before_date,
                PunchLocationModel.latitude.is_not(None),
            )
            .values(latitude=None, longitude=None, accuracy_meters=None)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount or 0

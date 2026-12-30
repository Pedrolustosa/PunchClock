from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.geolocation.domain.work_site import WorkSite
from punch_clock.modules.geolocation.infrastructure.models import WorkSiteModel


def to_entity(model: WorkSiteModel) -> WorkSite:
    return WorkSite(
        id=model.id,
        name=model.name,
        latitude=model.latitude,
        longitude=model.longitude,
        radius_meters=model.radius_meters,
        is_active=model.is_active,
    )


class SqlAlchemyWorkSiteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, site: WorkSite) -> None:
        self._session.add(
            WorkSiteModel(
                id=site.id,
                name=site.name,
                name_normalized=site.name_normalized,
                latitude=site.latitude,
                longitude=site.longitude,
                radius_meters=site.radius_meters,
                is_active=site.is_active,
            )
        )
        await self._session.flush()

    async def get(self, site_id: UUID) -> WorkSite | None:
        model = await self._session.get(WorkSiteModel, site_id)
        return to_entity(model) if model else None

    async def update(self, site: WorkSite) -> None:
        model = await self._session.get(WorkSiteModel, site.id)
        if model is None:
            return
        model.name = site.name
        model.name_normalized = site.name_normalized
        model.latitude = site.latitude
        model.longitude = site.longitude
        model.radius_meters = site.radius_meters
        model.is_active = site.is_active
        await self._session.flush()

    async def delete(self, site: WorkSite) -> None:
        await self._session.execute(delete(WorkSiteModel).where(WorkSiteModel.id == site.id))

    async def list_all(self) -> list[WorkSite]:
        result = await self._session.scalars(select(WorkSiteModel).order_by(WorkSiteModel.name))
        return [to_entity(model) for model in result]

    async def list_active(self) -> list[WorkSite]:
        result = await self._session.scalars(
            select(WorkSiteModel).where(WorkSiteModel.is_active.is_(True))
        )
        return [to_entity(model) for model in result]

    async def exists_name(self, name: str, except_id: UUID | None = None) -> bool:
        statement = select(WorkSiteModel.id).where(WorkSiteModel.name_normalized == name)
        if except_id is not None:
            statement = statement.where(WorkSiteModel.id != except_id)
        return (await self._session.scalar(statement.limit(1))) is not None

    async def count(self) -> int:
        return await self._session.scalar(select(func.count()).select_from(WorkSiteModel)) or 0

    async def count_active(self) -> int:
        statement = select(func.count()).where(WorkSiteModel.is_active.is_(True))
        return await self._session.scalar(statement) or 0

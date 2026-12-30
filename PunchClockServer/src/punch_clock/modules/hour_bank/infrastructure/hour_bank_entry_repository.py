from collections.abc import Collection
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
from punch_clock.modules.hour_bank.infrastructure.models import HourBankEntryModel


def to_entity(model: HourBankEntryModel) -> HourBankEntry:
    return HourBankEntry(
        id=model.id,
        user_id=model.user_id,
        work_date=model.work_date,
        kind=EntryKind(model.kind),
        seconds=model.seconds,
        reason=model.reason,
        created_by=model.created_by,
        created_at=model.created_at,
    )


class SqlAlchemyHourBankEntryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, entry: HourBankEntry) -> None:
        self._session.add(
            HourBankEntryModel(
                id=entry.id,
                user_id=entry.user_id,
                work_date=entry.work_date,
                kind=entry.kind.value,
                seconds=entry.seconds,
                reason=entry.reason,
                created_by=entry.created_by,
                created_at=entry.created_at,
            )
        )
        await self._session.flush()

    async def list_by_user(self, user_id: UUID) -> list[HourBankEntry]:
        result = await self._session.execute(
            select(HourBankEntryModel)
            .where(HourBankEntryModel.user_id == user_id)
            .order_by(HourBankEntryModel.work_date.desc(), HourBankEntryModel.created_at.desc())
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_by_users(self, user_ids: Collection[UUID]) -> list[HourBankEntry]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(HourBankEntryModel)
            .where(HourBankEntryModel.user_id.in_(list(user_ids)))
            .order_by(HourBankEntryModel.work_date.desc(), HourBankEntryModel.created_at.desc())
        )
        return [to_entity(model) for model in result.scalars()]

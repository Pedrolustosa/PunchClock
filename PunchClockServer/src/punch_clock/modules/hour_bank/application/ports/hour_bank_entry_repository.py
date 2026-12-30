from collections.abc import Collection
from typing import Protocol
from uuid import UUID

from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry


class HourBankEntryRepository(Protocol):
    async def add(self, entry: HourBankEntry) -> None: ...

    async def list_by_user(self, user_id: UUID) -> list[HourBankEntry]: ...

    async def list_by_users(self, user_ids: Collection[UUID]) -> list[HourBankEntry]: ...

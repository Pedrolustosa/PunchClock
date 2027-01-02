from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.hour_bank.infrastructure.models import HourBankEntryModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "hour_bank_entries"

ERASED_REASON = ""


class SqlAlchemyHourBankEntryEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        result = await self._session.execute(
            update(HourBankEntryModel)
            .where(
                HourBankEntryModel.user_id == user_id, HourBankEntryModel.reason != ERASED_REASON
            )
            .values(reason=ERASED_REASON)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)

from uuid import UUID

from sqlalchemy import or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.shared.personal_data import ErasureReport

TABLE = "adjustment_requests"

ERASED_REASON = ""


class SqlAlchemyAdjustmentEraser:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        result = await self._session.execute(
            update(AdjustmentRequestModel)
            .where(
                AdjustmentRequestModel.user_id == user_id,
                or_(
                    AdjustmentRequestModel.reason != ERASED_REASON,
                    AdjustmentRequestModel.decision_note.is_not(None),
                ),
            )
            .values(reason=ERASED_REASON, decision_note=None)
            .execution_options(synchronize_session=False)
        )
        return ErasureReport(TABLE, result.rowcount or 0)

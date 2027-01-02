import json
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.notifications.infrastructure.models import NotificationModel
from punch_clock.shared.notifications import NotificationKind
from punch_clock.shared.personal_data import ErasureReport

TABLE = "notifications"

REVIEW_LINK = "/adjustments/review/{}"

NAME_PARAM = "employeeName"


class SqlAlchemyNotificationEraser:
    def __init__(self, session: AsyncSession, adjustments: AdjustmentRepository) -> None:
        self._session = session
        self._adjustments = adjustments

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        deleted = await self._session.execute(
            delete(NotificationModel)
            .where(NotificationModel.user_id == user_id)
            .execution_options(synchronize_session=False)
        )
        links = [
            REVIEW_LINK.format(item) for item in await self._adjustments.list_ids_for_user(user_id)
        ]
        renamed = 0
        if links:
            sent_to_others = await self._session.scalars(
                select(NotificationModel).where(
                    NotificationModel.kind == NotificationKind.ADJUSTMENT_REQUESTED.value,
                    NotificationModel.link.in_(links),
                )
            )
            for model in sent_to_others:
                params = json.loads(model.params)
                if params.get(NAME_PARAM) is not None:
                    params[NAME_PARAM] = anonymized_name
                    model.params = json.dumps(params, ensure_ascii=False)
                    renamed += 1
            await self._session.flush()
        return ErasureReport(TABLE, (deleted.rowcount or 0) + renamed)

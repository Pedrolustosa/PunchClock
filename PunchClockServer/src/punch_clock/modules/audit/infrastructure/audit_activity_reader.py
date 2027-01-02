from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.personal_data import UserActivity

ACCOUNT_ACTIONS = (
    AuditAction.EMPLOYEE_DEACTIVATED.value,
    AuditAction.EMPLOYEE_REGISTRATION_REJECTED.value,
    AuditAction.AUTH_LOGIN_SUCCEEDED.value,
)


class SqlAlchemyAuditActivityReader:
    def __init__(self, session: AsyncSession, time_zone: ZoneInfo) -> None:
        self._session = session
        self._time_zone = time_zone

    async def activity(self, user_id: UUID) -> UserActivity:
        last = await self._session.scalar(
            select(func.max(AuditLogModel.occurred_at)).where(
                AuditLogModel.subject_user_id == user_id,
                AuditLogModel.action.in_(ACCOUNT_ACTIONS),
            )
        )
        return UserActivity(last_activity=last.astimezone(self._time_zone).date() if last else None)

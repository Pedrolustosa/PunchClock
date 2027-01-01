from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from punch_clock.core.config import Settings
from punch_clock.maintenance.purge_summary import PurgeSummary
from punch_clock.modules.audit.application.services.audit_logger_service import (
    AuditLoggerService,
)
from punch_clock.modules.audit.infrastructure.audit_log_repository import (
    SqlAlchemyAuditLogRepository,
)
from punch_clock.modules.auth.infrastructure.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from punch_clock.modules.notifications.infrastructure.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.audit import AuditAction, AuditEvent
from punch_clock.shared.clock import Clock


class DataPurger:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], settings: Settings, clock: Clock
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._clock = clock

    async def run(self, dry_run: bool) -> PurgeSummary:
        now = self._clock.now()
        notifications = await self._purge_notifications(
            now - timedelta(days=self._settings.retention_notifications_days), dry_run
        )
        refresh_tokens = await self._purge_refresh_tokens(
            now - timedelta(days=self._settings.retention_refresh_tokens_days), dry_run
        )
        summary = PurgeSummary(
            notifications=notifications, refresh_tokens=refresh_tokens, audit_logs=0
        )
        return await self._purge_audit(now, summary, dry_run)

    async def _purge_notifications(self, cutoff: datetime, dry_run: bool) -> int:
        async with self._sessions() as session:
            repository = SqlAlchemyNotificationRepository(session)
            if dry_run:
                return await repository.count_created_before(cutoff)
            deleted = await repository.delete_created_before(cutoff)
            await session.commit()
            return deleted

    async def _purge_refresh_tokens(self, cutoff: datetime, dry_run: bool) -> int:
        async with self._sessions() as session:
            repository = SqlAlchemyRefreshTokenRepository(session)
            if dry_run:
                return await repository.count_inactive_before(cutoff)
            deleted = await repository.delete_inactive_before(cutoff)
            await session.commit()
            return deleted

    async def _purge_audit(
        self, now: datetime, summary: PurgeSummary, dry_run: bool
    ) -> PurgeSummary:
        days = self._settings.retention_audit_days
        cutoff = now - timedelta(days=days)
        async with self._sessions() as session:
            logs = SqlAlchemyAuditLogRepository(session)
            if dry_run:
                counted = await logs.count_before(cutoff) if days else 0
                return PurgeSummary(summary.notifications, summary.refresh_tokens, counted)
            deleted = await logs.delete_before(cutoff) if days else 0
            result = PurgeSummary(summary.notifications, summary.refresh_tokens, deleted)
            audit = AuditLoggerService(SqlAlchemyUserRepository(session), logs, self._clock)
            await audit.record(
                AuditEvent.of(
                    AuditAction.MAINTENANCE_PURGED,
                    entity_id=None,
                    actor_id=None,
                    subject_user_id=None,
                    details={
                        "notifications": result.notifications,
                        "refreshTokens": result.refresh_tokens,
                        "auditLogs": result.audit_logs,
                    },
                )
            )
            await session.commit()
            return result

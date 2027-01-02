from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from punch_clock.core.anonymization import build_anonymize_employee_handler
from punch_clock.core.config import Settings
from punch_clock.maintenance.anonymization_summary import AnonymizationSummary
from punch_clock.modules.users.application.commands.anonymize_employee_command import (
    AnonymizeEmployeeCommand,
)
from punch_clock.modules.users.application.dtos.anonymization_result_dto import (
    AnonymizationResultDto,
)
from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.anonymization_source import AnonymizationSource
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.exceptions import AppError


class EmployeeAnonymizer:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], settings: Settings, clock: Clock
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._clock = clock

    async def anonymize(
        self,
        user_id: UUID,
        reason: AnonymizationReason,
        override_retention: bool,
        dry_run: bool,
        min_days: int | None = None,
    ) -> AnonymizationResultDto:
        async with self._sessions() as session:
            handler = build_anonymize_employee_handler(
                session, self._settings, self._clock, min_days
            )
            return await handler.handle(
                AnonymizeEmployeeCommand(
                    employee_id=user_id,
                    actor_id=None,
                    reason=reason,
                    source=AnonymizationSource.CLI,
                    override_retention=override_retention,
                    dry_run=dry_run,
                )
            )

    async def anonymize_inactive(
        self, inactive_days: int, reason: AnonymizationReason, dry_run: bool
    ) -> AnonymizationSummary:
        async with self._sessions() as session:
            candidates = await SqlAlchemyUserRepository(session).list_anonymization_candidates()
        min_days = max(inactive_days, self._settings.anonymization_min_days)
        summary = AnonymizationSummary()
        for user in candidates:
            try:
                await self.anonymize(user.id, reason, False, dry_run, min_days)
            except AppError as error:
                summary.skipped[error.code] += 1
            else:
                summary.anonymized.append(user.id)
        return summary

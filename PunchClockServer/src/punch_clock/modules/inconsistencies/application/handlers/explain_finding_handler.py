from uuid import UUID

from punch_clock.modules.auth.application.ports.attempt_limiter import AttemptLimiter
from punch_clock.modules.inconsistencies.application.commands.explain_finding_command import (
    ExplainFindingCommand,
)
from punch_clock.modules.inconsistencies.application.dtos.explanation_dto import ExplanationDto
from punch_clock.modules.inconsistencies.application.mappers import finding_entity_id
from punch_clock.modules.inconsistencies.application.ports.finding_explainer import (
    ExplainPayload,
    FindingExplainer,
)
from punch_clock.modules.inconsistencies.application.services.explain_prompt import clip_explanation
from punch_clock.modules.inconsistencies.application.services.finding_service import (
    FindingService,
    FindingView,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    ExplainerDisabledError,
    ExplainLimitReachedError,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.exceptions import ExternalServiceError
from punch_clock.shared.unit_of_work import UnitOfWork

SUCCEEDED = "Succeeded"
FAILED = "Failed"


def explain_key(user_id: UUID) -> str:
    return f"explain:user:{user_id}"


class ExplainFindingHandler:
    def __init__(
        self,
        service: FindingService,
        explainer: FindingExplainer,
        explainer_enabled: bool,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
        limiter: AttemptLimiter,
    ) -> None:
        self._service = service
        self._explainer = explainer
        self._explainer_enabled = explainer_enabled
        self._unit_of_work = unit_of_work
        self._audit = audit
        self._limiter = limiter

    async def handle(self, command: ExplainFindingCommand) -> ExplanationDto:
        if not self._explainer_enabled:
            raise ExplainerDisabledError()
        view = await self._service.find(
            command.actor, command.user_id, command.work_date, command.code
        )
        await self._consume_quota(command.actor.user_id)
        try:
            text = clip_explanation(await self._explainer.explain(ExplainPayload.of(view.finding)))
        except Exception:
            await self._record(command, view, FAILED)
            raise ExternalServiceError() from None
        if not text:
            await self._record(command, view, FAILED)
            raise ExternalServiceError()
        await self._record(command, view, SUCCEEDED)
        return ExplanationDto(text=text)

    async def _consume_quota(self, user_id: UUID) -> None:
        key = explain_key(user_id)
        try:
            wait = await self._limiter.retry_after(key)
            if wait is None:
                await self._limiter.record(key)
        except Exception:
            raise ExternalServiceError() from None
        if wait is not None:
            raise ExplainLimitReachedError(wait)

    async def _record(
        self, command: ExplainFindingCommand, view: FindingView, outcome: str
    ) -> None:
        await self._audit.record(
            AuditEvent.of(
                AuditAction.INCONSISTENCY_EXPLAINED,
                finding_entity_id(command.user_id, command.work_date, command.code),
                command.actor.user_id,
                command.user_id,
                {
                    "workDate": command.work_date,
                    "code": command.code,
                    "severity": view.finding.severity,
                    "outcome": outcome,
                },
            )
        )
        await self._unit_of_work.commit()

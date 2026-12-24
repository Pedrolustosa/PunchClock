from punch_clock.modules.audit.application.dtos.audit_action_dto import AuditActionDto
from punch_clock.modules.audit.application.queries.list_audit_actions_query import (
    ListAuditActionsQuery,
)
from punch_clock.modules.audit.application.responses.audit_actions_response import (
    AuditActionsResponse,
)
from punch_clock.shared.audit import AuditAction


class ListAuditActionsHandler:
    async def handle(self, query: ListAuditActionsQuery) -> AuditActionsResponse:
        return AuditActionsResponse(
            items=[
                AuditActionDto(action=action.value, entity_type=action.entity_type)
                for action in AuditAction
            ]
        )

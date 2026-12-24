from punch_clock.modules.audit.application.dtos.audit_action_dto import AuditActionDto
from punch_clock.shared.schemas import CamelModel


class AuditActionsResponse(CamelModel):
    items: list[AuditActionDto]

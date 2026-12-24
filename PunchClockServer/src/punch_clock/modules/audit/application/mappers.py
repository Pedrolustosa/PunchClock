from punch_clock.modules.audit.application.dtos.audit_log_dto import AuditLogDto
from punch_clock.modules.audit.domain.audit_log import AuditLog


def to_audit_log_dto(log: AuditLog) -> AuditLogDto:
    return AuditLogDto(
        id=log.id,
        occurred_at=log.occurred_at,
        actor_id=log.actor_id,
        actor_name=log.actor_name,
        actor_email=log.actor_email,
        action=log.action,
        entity_type=log.entity_type,
        entity_id=log.entity_id,
        subject_user_id=log.subject_user_id,
        subject_name=log.subject_name,
        details=log.details,
    )

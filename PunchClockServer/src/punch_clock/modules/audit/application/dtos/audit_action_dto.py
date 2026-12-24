from punch_clock.shared.schemas import CamelModel


class AuditActionDto(CamelModel):
    action: str
    entity_type: str

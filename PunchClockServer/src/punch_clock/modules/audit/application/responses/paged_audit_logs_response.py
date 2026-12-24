from punch_clock.modules.audit.application.dtos.audit_log_dto import AuditLogDto
from punch_clock.shared.schemas import CamelModel


class PagedAuditLogsResponse(CamelModel):
    items: list[AuditLogDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int

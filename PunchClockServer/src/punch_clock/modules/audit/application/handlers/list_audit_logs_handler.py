from datetime import UTC, date, datetime, time, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from punch_clock.modules.audit.application.mappers import to_audit_log_dto
from punch_clock.modules.audit.application.ports.audit_log_repository import AuditLogRepository
from punch_clock.modules.audit.application.queries.list_audit_logs_query import (
    ListAuditLogsQuery,
)
from punch_clock.modules.audit.application.responses.paged_audit_logs_response import (
    PagedAuditLogsResponse,
)


def start_of_day(day: date, time_zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=time_zone).astimezone(UTC)


class ListAuditLogsHandler:
    def __init__(self, logs: AuditLogRepository, time_zone: ZoneInfo) -> None:
        self._logs = logs
        self._time_zone = time_zone

    async def handle(self, query: ListAuditLogsQuery) -> PagedAuditLogsResponse:
        date_from = start_of_day(query.date_from, self._time_zone) if query.date_from else None
        date_to = (
            start_of_day(query.date_to + timedelta(days=1), self._time_zone)
            if query.date_to
            else None
        )
        logs, total = await self._logs.search(
            date_from,
            date_to,
            query.entity_type,
            query.action,
            query.search,
            query.page,
            query.page_size,
        )
        return PagedAuditLogsResponse(
            items=[to_audit_log_dto(log) for log in logs],
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )

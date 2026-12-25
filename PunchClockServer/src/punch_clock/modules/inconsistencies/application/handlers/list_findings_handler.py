from math import ceil

from punch_clock.modules.inconsistencies.application.mappers import to_finding_dto, to_summary_dto
from punch_clock.modules.inconsistencies.application.queries.list_findings_query import (
    ListFindingsQuery,
)
from punch_clock.modules.inconsistencies.application.responses.paged_findings_response import (
    PagedFindingsResponse,
)
from punch_clock.modules.inconsistencies.application.services.finding_service import (
    FindingFilters,
    FindingService,
)


class ListFindingsHandler:
    def __init__(self, service: FindingService, explainer_enabled: bool) -> None:
        self._service = service
        self._explainer_enabled = explainer_enabled

    async def handle(self, query: ListFindingsQuery) -> PagedFindingsResponse:
        date_from, date_to = self._service.resolve_period(query.date_from, query.date_to)
        views = await self._service.collect(
            query.actor,
            FindingFilters(
                date_from=date_from,
                date_to=date_to,
                user_id=query.user_id,
                department=query.department,
                severity=query.severity,
                code=query.code,
                include_dismissed=query.include_dismissed,
            ),
        )
        start = (query.page - 1) * query.page_size
        return PagedFindingsResponse(
            date_from=date_from,
            date_to=date_to,
            items=[to_finding_dto(view) for view in views[start : start + query.page_size]],
            page=query.page,
            page_size=query.page_size,
            total_items=len(views),
            total_pages=ceil(len(views) / query.page_size),
            summary=to_summary_dto(views),
            explainer_enabled=self._explainer_enabled,
        )

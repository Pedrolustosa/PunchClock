from datetime import date

from punch_clock.modules.inconsistencies.application.dtos.finding_dto import FindingDto
from punch_clock.modules.inconsistencies.application.dtos.findings_summary_dto import (
    FindingsSummaryDto,
)
from punch_clock.shared.schemas import CamelModel


class PagedFindingsResponse(CamelModel):
    date_from: date
    date_to: date
    items: list[FindingDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    summary: FindingsSummaryDto
    explainer_enabled: bool

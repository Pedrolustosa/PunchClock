from datetime import date

from punch_clock.modules.reports.application.dtos.occurrence_dto import OccurrenceDto
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.shared.schemas import CamelModel


class OccurrencesResponse(CamelModel):
    date_from: date
    date_to: date
    items: list[OccurrenceDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    summary: dict[OccurrenceType, int]

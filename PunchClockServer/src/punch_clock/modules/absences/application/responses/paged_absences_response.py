from punch_clock.modules.absences.application.dtos.absence_dto import AbsenceDto
from punch_clock.shared.schemas import CamelModel


class PagedAbsencesResponse(CamelModel):
    items: list[AbsenceDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int

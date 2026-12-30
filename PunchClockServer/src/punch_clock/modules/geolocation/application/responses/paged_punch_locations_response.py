from datetime import date

from punch_clock.modules.geolocation.application.dtos.punch_location_dto import PunchLocationDto
from punch_clock.shared.schemas import CamelModel


class PagedPunchLocationsResponse(CamelModel):
    date_from: date
    date_to: date
    items: list[PunchLocationDto]
    page: int
    page_size: int
    total_items: int
    total_pages: int

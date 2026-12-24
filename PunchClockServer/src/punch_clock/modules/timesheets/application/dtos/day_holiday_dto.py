from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class DayHolidayDto(CamelModel):
    id: UUID
    name: str
    kind: str

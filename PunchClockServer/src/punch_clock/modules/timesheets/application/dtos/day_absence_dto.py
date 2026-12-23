from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class DayAbsenceDto(CamelModel):
    id: UUID
    kind: str

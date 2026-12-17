from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class RoleDto(CamelModel):
    id: UUID
    name: str

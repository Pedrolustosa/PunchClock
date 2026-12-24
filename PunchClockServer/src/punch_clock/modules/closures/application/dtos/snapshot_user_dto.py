from uuid import UUID

from punch_clock.shared.schemas import CamelModel


class SnapshotUserDto(CamelModel):
    id: UUID
    full_name: str
    email: str

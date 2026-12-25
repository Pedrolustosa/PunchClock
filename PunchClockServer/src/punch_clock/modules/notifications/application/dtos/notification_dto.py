from datetime import datetime
from uuid import UUID

from punch_clock.shared.notifications import NotificationKind
from punch_clock.shared.schemas import CamelModel


class NotificationDto(CamelModel):
    id: UUID
    kind: NotificationKind
    params: dict[str, str | int | None]
    link: str
    created_at: datetime
    read_at: datetime | None
    is_read: bool

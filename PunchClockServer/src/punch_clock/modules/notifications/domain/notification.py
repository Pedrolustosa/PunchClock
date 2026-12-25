from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from punch_clock.shared.notifications import NotificationKind, NotificationParams


@dataclass(frozen=True, slots=True)
class Notification:
    id: UUID
    user_id: UUID
    kind: NotificationKind
    params: NotificationParams
    link: str
    created_at: datetime
    read_at: datetime | None = None
    dedupe_key: str | None = None

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ListMyNotificationsQuery:
    user_id: UUID
    unread_only: bool = False
    page: int = 1
    page_size: int = 20

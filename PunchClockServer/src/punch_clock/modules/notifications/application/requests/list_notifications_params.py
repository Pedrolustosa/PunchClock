from pydantic import Field

from punch_clock.shared.schemas import CamelModel


class ListNotificationsParams(CamelModel):
    unread_only: bool = False
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=50)

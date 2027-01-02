from typing import ClassVar

from punch_clock.shared.exceptions import NotFoundError


class NotificationNotFoundError(NotFoundError):
    code: ClassVar[str] = "notification.not_found"

    def __init__(self) -> None:
        super().__init__("Notification not found.")


class UnsafeNotificationLinkError(ValueError):
    def __init__(self, link: str) -> None:
        super().__init__(f"Unsafe notification link: {link!r}.")

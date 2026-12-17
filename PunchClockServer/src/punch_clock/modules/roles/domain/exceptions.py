from punch_clock.shared.exceptions import NotFoundError


class RoleNotFoundError(NotFoundError):
    def __init__(self, name: str) -> None:
        super().__init__(f"Role '{name}' was not found.")

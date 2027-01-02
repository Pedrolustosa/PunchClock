from typing import ClassVar

from punch_clock.shared.exceptions import NotFoundError, ProblemParams


class RoleNotFoundError(NotFoundError):
    code: ClassVar[str] = "role.not_found"

    def __init__(self, name: str) -> None:
        super().__init__(f"Role '{name}' was not found.")
        self.name = name

    @property
    def params(self) -> ProblemParams:
        return {"role": self.name}

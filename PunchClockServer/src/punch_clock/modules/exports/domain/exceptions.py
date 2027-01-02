from typing import ClassVar

from punch_clock.shared.exceptions import BusinessRuleError, ProblemParams


class ExportTooLargeError(BusinessRuleError):
    code: ClassVar[str] = "export.too_large"

    def __init__(self, limit: int) -> None:
        super().__init__(
            f"The export would include more than {limit} rows. "
            "Shorten the period or refine the filters."
        )
        self.limit = limit

    @property
    def params(self) -> ProblemParams:
        return {"maxRows": self.limit}


class MissingLabelError(KeyError):
    def __init__(self, lang: str, key: str) -> None:
        super().__init__(f"Missing export label '{key}' for language '{lang}'.")
        self.lang = lang
        self.key = key

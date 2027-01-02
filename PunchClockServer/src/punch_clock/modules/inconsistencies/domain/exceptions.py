from typing import ClassVar

from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    TooManyRequestsError,
    UnprocessableError,
)


class FindingNotFoundError(NotFoundError):
    code: ClassVar[str] = "inconsistency.not_found"

    def __init__(self) -> None:
        super().__init__("Inconsistency not found.")


class FindingAlreadyDismissedError(ConflictError):
    code: ClassVar[str] = "inconsistency.already_dismissed"

    def __init__(self) -> None:
        super().__init__("This inconsistency has already been dismissed.")


class DismissalNotFoundError(NotFoundError):
    code: ClassVar[str] = "inconsistency.not_dismissed"

    def __init__(self) -> None:
        super().__init__("This inconsistency is not dismissed.")


class ExplainerDisabledError(BusinessRuleError):
    code: ClassVar[str] = "inconsistency.explainer_disabled"

    def __init__(self) -> None:
        super().__init__("AI explanation is not enabled.")


class ExplainLimitReachedError(TooManyRequestsError):
    code: ClassVar[str] = "inconsistency.explain_limit_reached"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            "The hourly explanation limit was reached. Try again later.",
            retry_after_seconds,
        )


class ExplanationUnavailableError(ExternalServiceError):
    code: ClassVar[str] = "inconsistency.explanation_unavailable"

    def __init__(self) -> None:
        super().__init__("The explanation could not be generated right now.")


class InvalidFindingPeriodError(UnprocessableError):
    code: ClassVar[str] = "inconsistency.invalid_period"

    def __init__(self, message: str, field: str = "to") -> None:
        super().__init__(message, field=field)

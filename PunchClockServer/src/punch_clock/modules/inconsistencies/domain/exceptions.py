from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    TooManyRequestsError,
    UnprocessableError,
)


class FindingNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Inconsistência não encontrada.")


class FindingAlreadyDismissedError(ConflictError):
    def __init__(self) -> None:
        super().__init__("Esta inconsistência já foi dispensada.")


class DismissalNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Esta inconsistência não está dispensada.")


class ExplainerDisabledError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("Explicação por IA não está habilitada.")


class ExplainLimitReachedError(TooManyRequestsError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            "Limite de explicações por hora atingido. Tente novamente mais tarde.",
            retry_after_seconds,
        )


class InvalidFindingPeriodError(UnprocessableError):
    def __init__(self, message: str, field: str = "to") -> None:
        super().__init__(message, field=field)

from typing import ClassVar

ProblemParams = dict[str, int | str]


class AppError(Exception):
    code: ClassVar[str] = "error.application"

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field

    @property
    def params(self) -> ProblemParams:
        return {}


class NotFoundError(AppError):
    code: ClassVar[str] = "error.not_found"


class ConflictError(AppError):
    code: ClassVar[str] = "error.conflict"


class UnauthorizedError(AppError):
    code: ClassVar[str] = "error.unauthorized"


class ForbiddenError(AppError):
    code: ClassVar[str] = "error.forbidden"


class BusinessRuleError(AppError):
    code: ClassVar[str] = "error.business_rule"


class UnprocessableError(AppError):
    code: ClassVar[str] = "error.unprocessable"


class TooManyRequestsError(AppError):
    code: ClassVar[str] = "error.too_many_requests"

    def __init__(self, message: str, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ExternalServiceError(AppError):
    code: ClassVar[str] = "error.external_service"

    def __init__(self, message: str = "The service is unavailable right now.") -> None:
        super().__init__(message)

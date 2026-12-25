class AppError(Exception):
    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


class NotFoundError(AppError):
    pass


class ConflictError(AppError):
    pass


class UnauthorizedError(AppError):
    pass


class ForbiddenError(AppError):
    pass


class BusinessRuleError(AppError):
    pass


class UnprocessableError(AppError):
    pass


class ExternalServiceError(AppError):
    def __init__(self, message: str = "Não foi possível gerar a explicação agora.") -> None:
        super().__init__(message)

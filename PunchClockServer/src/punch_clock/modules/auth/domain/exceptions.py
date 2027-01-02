from typing import ClassVar

from punch_clock.shared.exceptions import (
    ForbiddenError,
    TooManyRequestsError,
    UnauthorizedError,
)


class InvalidCredentialsError(UnauthorizedError):
    code: ClassVar[str] = "auth.invalid_credentials"

    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class InvalidRefreshTokenError(UnauthorizedError):
    code: ClassVar[str] = "auth.invalid_refresh_token"

    def __init__(self) -> None:
        super().__init__("Invalid or expired refresh token.")


class InvalidAccessTokenError(UnauthorizedError):
    code: ClassVar[str] = "auth.invalid_access_token"

    def __init__(self) -> None:
        super().__init__("Invalid or expired access token.")


class AuthenticationRequiredError(UnauthorizedError):
    code: ClassVar[str] = "auth.authentication_required"

    def __init__(self) -> None:
        super().__init__("Authentication is required.")


class TooManyLoginAttemptsError(TooManyRequestsError):
    code: ClassVar[str] = "auth.too_many_login_attempts"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many sign-in attempts. Try again later.", retry_after_seconds)


class TooManyRegistrationsError(TooManyRequestsError):
    code: ClassVar[str] = "auth.too_many_registrations"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many sign-up attempts. Try again later.", retry_after_seconds)


class SelfRegistrationDisabledError(ForbiddenError):
    code: ClassVar[str] = "auth.registration_disabled"

    def __init__(self) -> None:
        super().__init__("Public sign-up is disabled.")


class EmailDomainNotAllowedError(ForbiddenError):
    code: ClassVar[str] = "auth.email_domain_not_allowed"

    def __init__(self) -> None:
        super().__init__("This email domain is not accepted for sign-up.", "email")


class RegistrationPendingError(ForbiddenError):
    code: ClassVar[str] = "auth.registration_pending"

    def __init__(self) -> None:
        super().__init__("The registration is waiting for HR approval.")


class RegistrationRejectedError(ForbiddenError):
    code: ClassVar[str] = "auth.registration_rejected"

    def __init__(self) -> None:
        super().__init__("The registration was not approved.")

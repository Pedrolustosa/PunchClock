from punch_clock.shared.exceptions import TooManyRequestsError, UnauthorizedError


class InvalidCredentialsError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class InvalidRefreshTokenError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Invalid or expired refresh token.")


class InvalidAccessTokenError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Invalid or expired access token.")


class AuthenticationRequiredError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__("Authentication is required.")


class TooManyLoginAttemptsError(TooManyRequestsError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many sign-in attempts. Try again later.", retry_after_seconds)


class TooManyRegistrationsError(TooManyRequestsError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many sign-up attempts. Try again later.", retry_after_seconds)

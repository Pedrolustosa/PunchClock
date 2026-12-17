from punch_clock.shared.exceptions import UnauthorizedError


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

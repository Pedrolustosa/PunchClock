from enum import StrEnum


class LoginFailureReason(StrEnum):
    INVALID_CREDENTIALS = "InvalidCredentials"
    INACTIVE = "Inactive"
    PENDING = "Pending"
    REJECTED = "Rejected"
    RATE_LIMITED = "RateLimited"

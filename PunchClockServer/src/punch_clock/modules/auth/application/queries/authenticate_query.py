from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuthenticateQuery:
    access_token: str

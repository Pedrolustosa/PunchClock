from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RegisterCommand:
    full_name: str
    email: str
    phone_number: str | None
    password: str
    client_address: str | None = None

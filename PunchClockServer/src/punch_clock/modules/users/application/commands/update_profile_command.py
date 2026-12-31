from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class UpdateProfileCommand:
    user_id: UUID
    full_name: str
    phone_number: str | None
    current_password: str | None
    new_password: str | None
    refresh_token: str | None = None

import re

PHONE_PATTERN = re.compile(r"^\+?[0-9()\-\s]{8,30}$")


def validate_password_strength(value: str) -> str:
    if not any(char.isupper() for char in value):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not any(char.islower() for char in value):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not any(char.isdigit() for char in value):
        raise ValueError("Password must contain at least one number.")
    return value


def validate_phone_number(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    if not PHONE_PATTERN.fullmatch(value.strip()):
        raise ValueError("Phone number is invalid.")
    return value

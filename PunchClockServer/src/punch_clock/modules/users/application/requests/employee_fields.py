import re

from punch_clock.shared.text import normalize_optional

REGISTRATION_NUMBER_PATTERN = re.compile(r"^[A-Za-z0-9-]+$")
REGISTRATION_NUMBER_MAX_LENGTH = 20
DETAIL_MAX_LENGTH = 80


def normalize_registration_number(value: str | None) -> str | None:
    normalized = normalize_optional(value)
    if normalized is None:
        return None
    if len(normalized) > REGISTRATION_NUMBER_MAX_LENGTH:
        raise ValueError(
            f"Registration number must be at most {REGISTRATION_NUMBER_MAX_LENGTH} characters."
        )
    if not REGISTRATION_NUMBER_PATTERN.fullmatch(normalized):
        raise ValueError("Registration number may contain only letters, numbers and hyphens.")
    return normalized.upper()


def normalize_detail(value: str | None) -> str | None:
    normalized = normalize_optional(value)
    if normalized is not None and len(normalized) > DETAIL_MAX_LENGTH:
        raise ValueError(f"Must be at most {DETAIL_MAX_LENGTH} characters.")
    return normalized

import pytest
from pydantic import ValidationError

from punch_clock.modules.auth.application.requests.register_request import RegisterRequest


def build_request(password: str) -> RegisterRequest:
    return RegisterRequest(
        full_name="John Doe",
        email="john@punchclock.dev",
        phone_number=None,
        password=password,
    )


def test_valid_password_is_accepted() -> None:
    assert build_request("Secret123").password == "Secret123"


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Ab1", "at least 8 characters"),
        ("secret123", "uppercase"),
        ("SECRET123", "lowercase"),
        ("SecretPass", "number"),
    ],
)
def test_invalid_password_is_rejected(password: str, message: str) -> None:
    with pytest.raises(ValidationError) as error:
        build_request(password)

    assert message in str(error.value)

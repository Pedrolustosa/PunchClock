import pytest

from punch_clock.modules.notifications.domain.safe_link import is_safe_link


@pytest.mark.parametrize(
    "link",
    [
        "/adjustments",
        "/adjustments/review/0b6f",
        "/timesheet?month=2026-11",
        "/adjustments/new?date=2026-12-22",
    ],
)
def test_internal_links_are_safe(link: str) -> None:
    assert is_safe_link(link) is True


@pytest.mark.parametrize(
    "link",
    [
        "",
        "adjustments",
        "//evil.example.com",
        "https://evil.example.com",
        "/redirect?to=https://evil.example.com",
        "javascript:alert(1)",
    ],
)
def test_external_or_relative_links_are_rejected(link: str) -> None:
    assert is_safe_link(link) is False

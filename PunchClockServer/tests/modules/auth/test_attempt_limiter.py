from datetime import UTC, datetime, timedelta

from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from tests.fakes import FixedClock

START = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)


def build() -> tuple[InMemoryAttemptLimiter, FixedClock]:
    clock = FixedClock(START)
    return InMemoryAttemptLimiter(3, timedelta(minutes=15), clock), clock


async def test_allows_until_the_limit_then_reports_seconds_left() -> None:
    limiter, clock = build()

    for _ in range(2):
        await limiter.record("key")
    allowed = await limiter.retry_after("key")
    await limiter.record("key")
    clock.current = START + timedelta(minutes=5)

    assert allowed is None
    assert await limiter.retry_after("key") == 600


async def test_window_slides_and_old_attempts_expire() -> None:
    limiter, clock = build()
    for _ in range(3):
        await limiter.record("key")

    clock.current = START + timedelta(minutes=15)

    assert await limiter.retry_after("key") is None


async def test_reset_clears_only_that_key() -> None:
    limiter, _ = build()
    for key in ("a", "b"):
        for _ in range(3):
            await limiter.record(key)

    await limiter.reset("a")

    assert await limiter.retry_after("a") is None
    assert await limiter.retry_after("b") is not None

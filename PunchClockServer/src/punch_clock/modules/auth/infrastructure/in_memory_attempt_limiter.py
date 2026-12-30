import math
from collections import deque
from datetime import datetime, timedelta

from punch_clock.shared.clock import Clock

MAX_TRACKED_KEYS = 10_000


class InMemoryAttemptLimiter:
    def __init__(self, max_attempts: int, window: timedelta, clock: Clock) -> None:
        self._max_attempts = max_attempts
        self._window = window
        self._clock = clock
        self._attempts: dict[str, deque[datetime]] = {}

    async def retry_after(self, key: str) -> int | None:
        now = self._clock.now()
        attempts = self._recent(key, now)
        if len(attempts) < self._max_attempts:
            return None
        remaining = attempts[0] + self._window - now
        return max(1, math.ceil(remaining.total_seconds()))

    async def record(self, key: str) -> None:
        now = self._clock.now()
        if key not in self._attempts and len(self._attempts) >= MAX_TRACKED_KEYS:
            self._discard_expired(now)
        attempts = self._attempts.setdefault(key, deque())
        attempts.append(now)
        while len(attempts) > self._max_attempts:
            attempts.popleft()

    async def reset(self, key: str) -> None:
        self._attempts.pop(key, None)

    def _recent(self, key: str, now: datetime) -> deque[datetime]:
        attempts = self._attempts.get(key)
        if attempts is None:
            return deque()
        while attempts and attempts[0] + self._window <= now:
            attempts.popleft()
        if not attempts:
            del self._attempts[key]
        return attempts

    def _discard_expired(self, now: datetime) -> None:
        for key in list(self._attempts):
            self._recent(key, now)

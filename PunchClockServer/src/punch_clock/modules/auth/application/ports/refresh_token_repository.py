from typing import Protocol

from punch_clock.modules.auth.domain.refresh_token import RefreshToken


class RefreshTokenRepository(Protocol):
    async def add(self, token: RefreshToken) -> None: ...

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None: ...

    async def update(self, token: RefreshToken) -> None: ...

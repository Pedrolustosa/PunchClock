import asyncio
import secrets
from functools import cache

from pwdlib import PasswordHash


@cache
def dummy_password_hash() -> str:
    return PasswordHash.recommended().hash(secrets.token_urlsafe(32))


class Argon2PasswordHasher:
    def __init__(self) -> None:
        self._password_hash = PasswordHash.recommended()

    async def hash(self, password: str) -> str:
        return await asyncio.to_thread(self._password_hash.hash, password)

    async def verify(self, password: str, password_hash: str) -> bool:
        return await asyncio.to_thread(self._password_hash.verify, password, password_hash)

    async def dummy_hash(self) -> str:
        return await asyncio.to_thread(dummy_password_hash)

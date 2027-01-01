from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.auth.domain.refresh_token import RefreshToken
from punch_clock.modules.auth.infrastructure.models import RefreshTokenModel


def to_entity(model: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=model.id,
        user_id=model.user_id,
        token_hash=model.token_hash,
        expires_at=model.expires_at,
        created_at=model.created_at,
        revoked_at=model.revoked_at,
    )


def inactive_before(cutoff: datetime) -> ColumnElement[bool]:
    return or_(RefreshTokenModel.expires_at < cutoff, RefreshTokenModel.revoked_at < cutoff)


class SqlAlchemyRefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: RefreshToken) -> None:
        self._session.add(
            RefreshTokenModel(
                id=token.id,
                user_id=token.user_id,
                token_hash=token.token_hash,
                expires_at=token.expires_at,
                created_at=token.created_at,
                revoked_at=token.revoked_at,
            )
        )
        await self._session.flush()

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        result = await self._session.execute(
            select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
        )
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def revoke(self, token_id: UUID, revoked_at: datetime) -> bool:
        result = await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.id == token_id, RefreshTokenModel.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def revoke_all_for_user(
        self, user_id: UUID, revoked_at: datetime, keep: UUID | None = None
    ) -> None:
        statement = update(RefreshTokenModel).where(
            RefreshTokenModel.user_id == user_id, RefreshTokenModel.revoked_at.is_(None)
        )
        if keep is not None:
            statement = statement.where(RefreshTokenModel.id != keep)
        await self._session.execute(statement.values(revoked_at=revoked_at))

    async def count_inactive_before(self, cutoff: datetime) -> int:
        total = await self._session.scalar(select(func.count()).where(inactive_before(cutoff)))
        return total or 0

    async def delete_inactive_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(RefreshTokenModel)
            .where(inactive_before(cutoff))
            .execution_options(synchronize_session=False)
        )
        return result.rowcount or 0

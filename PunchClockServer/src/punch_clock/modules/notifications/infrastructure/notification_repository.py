import json
from collections.abc import Collection, Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.modules.notifications.infrastructure.models import NotificationModel
from punch_clock.shared.notifications import NotificationKind


def to_entity(model: NotificationModel) -> Notification:
    return Notification(
        id=model.id,
        user_id=model.user_id,
        kind=NotificationKind(model.kind),
        params=json.loads(model.params),
        link=model.link,
        created_at=model.created_at,
        read_at=model.read_at,
        dedupe_key=model.dedupe_key,
    )


class SqlAlchemyNotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_many(self, notifications: Sequence[Notification]) -> None:
        self._session.add_all(
            NotificationModel(
                id=notification.id,
                user_id=notification.user_id,
                kind=notification.kind.value,
                params=json.dumps(notification.params, ensure_ascii=False),
                link=notification.link,
                created_at=notification.created_at,
                read_at=notification.read_at,
                dedupe_key=notification.dedupe_key,
            )
            for notification in notifications
        )
        await self._session.flush()

    async def exists_by_dedupe_key(self, user_id: UUID, key: str) -> bool:
        return bool(
            await self._session.scalar(
                select(
                    exists().where(
                        NotificationModel.user_id == user_id, NotificationModel.dedupe_key == key
                    )
                )
            )
        )

    async def existing_dedupe_keys(self, user_id: UUID, keys: Collection[str]) -> set[str]:
        if not keys:
            return set()
        result = await self._session.execute(
            select(NotificationModel.dedupe_key).where(
                NotificationModel.user_id == user_id,
                NotificationModel.dedupe_key.in_(list(keys)),
            )
        )
        return {key for key in result.scalars() if key is not None}

    async def get_for_user(self, notification_id: UUID, user_id: UUID) -> Notification | None:
        model = await self._session.scalar(
            select(NotificationModel).where(
                NotificationModel.id == notification_id, NotificationModel.user_id == user_id
            )
        )
        return to_entity(model) if model else None

    async def mark_read(self, notification_id: UUID, user_id: UUID, now: datetime) -> bool:
        result = await self._session.execute(
            update(NotificationModel)
            .where(
                NotificationModel.id == notification_id,
                NotificationModel.user_id == user_id,
                NotificationModel.read_at.is_(None),
            )
            .values(read_at=now)
        )
        if result.rowcount:
            return True
        return await self.get_for_user(notification_id, user_id) is not None

    async def mark_all_read(self, user_id: UUID, now: datetime) -> int:
        result = await self._session.execute(
            update(NotificationModel)
            .where(NotificationModel.user_id == user_id, NotificationModel.read_at.is_(None))
            .values(read_at=now)
        )
        return result.rowcount or 0

    async def search(
        self, user_id: UUID, unread_only: bool, page: int, page_size: int
    ) -> tuple[list[Notification], int]:
        statement = select(NotificationModel).where(NotificationModel.user_id == user_id)
        if unread_only:
            statement = statement.where(NotificationModel.read_at.is_(None))
        total = await self._session.scalar(select(func.count()).select_from(statement.subquery()))
        result = await self._session.execute(
            statement.order_by(NotificationModel.created_at.desc(), NotificationModel.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0

    async def count_unread(self, user_id: UUID) -> int:
        total = await self._session.scalar(
            select(func.count()).where(
                NotificationModel.user_id == user_id, NotificationModel.read_at.is_(None)
            )
        )
        return total or 0

    async def count_created_before(self, cutoff: datetime) -> int:
        total = await self._session.scalar(
            select(func.count()).where(NotificationModel.created_at < cutoff)
        )
        return total or 0

    async def delete_created_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(NotificationModel)
            .where(NotificationModel.created_at < cutoff)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount or 0

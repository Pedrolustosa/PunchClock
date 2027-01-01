import json
from datetime import datetime

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.audit.domain.audit_log import AuditLog
from punch_clock.modules.audit.infrastructure.models import AuditLogModel

LIKE_ESCAPE = "\\"


def escape_like(term: str) -> str:
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def to_entity(model: AuditLogModel) -> AuditLog:
    return AuditLog(
        id=model.id,
        occurred_at=model.occurred_at,
        actor_id=model.actor_id,
        actor_name=model.actor_name,
        actor_email=model.actor_email,
        action=model.action,
        entity_type=model.entity_type,
        entity_id=model.entity_id,
        subject_user_id=model.subject_user_id,
        subject_name=model.subject_name,
        details=json.loads(model.details),
    )


def filter_logs(
    date_from: datetime | None,
    date_to: datetime | None,
    entity_type: str | None,
    action: str | None,
    search: str | None,
) -> Select[tuple[AuditLogModel]]:
    statement = select(AuditLogModel)
    if date_from is not None:
        statement = statement.where(AuditLogModel.occurred_at >= date_from)
    if date_to is not None:
        statement = statement.where(AuditLogModel.occurred_at < date_to)
    if entity_type is not None:
        statement = statement.where(AuditLogModel.entity_type == entity_type)
    if action is not None:
        statement = statement.where(AuditLogModel.action == action)
    if search:
        pattern = f"%{escape_like(search)}%"
        statement = statement.where(
            or_(
                AuditLogModel.actor_name.ilike(pattern, escape=LIKE_ESCAPE),
                AuditLogModel.actor_email.ilike(pattern, escape=LIKE_ESCAPE),
                AuditLogModel.subject_name.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return statement


class SqlAlchemyAuditLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, log: AuditLog) -> None:
        self._session.add(
            AuditLogModel(
                id=log.id,
                occurred_at=log.occurred_at,
                actor_id=log.actor_id,
                actor_name=log.actor_name,
                actor_email=log.actor_email,
                action=log.action,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                subject_user_id=log.subject_user_id,
                subject_name=log.subject_name,
                details=json.dumps(log.details, ensure_ascii=False),
            )
        )

    async def search(
        self,
        date_from: datetime | None,
        date_to: datetime | None,
        entity_type: str | None,
        action: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]:
        filtered = filter_logs(date_from, date_to, entity_type, action, search)
        total = await self._session.scalar(select(func.count()).select_from(filtered.subquery()))
        result = await self._session.execute(
            filtered.order_by(AuditLogModel.occurred_at.desc(), AuditLogModel.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0

    async def count_before(self, cutoff: datetime) -> int:
        total = await self._session.scalar(
            select(func.count()).where(AuditLogModel.occurred_at < cutoff)
        )
        return total or 0

    async def delete_before(self, cutoff: datetime) -> int:
        result = await self._session.execute(
            delete(AuditLogModel)
            .where(AuditLogModel.occurred_at < cutoff)
            .execution_options(synchronize_session=False)
        )
        return result.rowcount or 0

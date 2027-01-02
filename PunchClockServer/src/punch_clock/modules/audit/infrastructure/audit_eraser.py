import json
from collections.abc import AsyncIterator, Collection
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, not_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.personal_data import ErasureReport

TABLE = "audit_logs"

BATCH_SIZE = 500

IDENTITY_KEYS = frozenset({"email", "emailHash", "phoneNumber", "registrationNumber", "jobTitle"})

NAME_KEY = "fullName"

MANAGER_KEY = "manager"

CHANGES_KEY = "changes"

MANAGER_ACTIONS = (AuditAction.EMPLOYEE_CREATED.value, AuditAction.EMPLOYEE_UPDATED.value)


def renamed(value: Any, names: Collection[str], anonymized_name: str) -> Any:
    return anonymized_name if isinstance(value, str) and value in names else value


def scrub_subject(details: dict[str, Any], anonymized_name: str) -> dict[str, Any]:
    cleaned = dict(details)
    for key in IDENTITY_KEYS & cleaned.keys():
        cleaned[key] = None
    if NAME_KEY in cleaned:
        cleaned[NAME_KEY] = anonymized_name
    changes = cleaned.get(CHANGES_KEY)
    if isinstance(changes, dict):
        changes = dict(changes)
        for key in IDENTITY_KEYS & changes.keys():
            changes[key] = [None, None]
        if NAME_KEY in changes:
            changes[NAME_KEY] = [anonymized_name, anonymized_name]
        cleaned[CHANGES_KEY] = changes
    return cleaned


def scrub_manager(
    details: dict[str, Any], names: Collection[str], anonymized_name: str
) -> dict[str, Any]:
    cleaned = dict(details)
    if MANAGER_KEY in cleaned:
        cleaned[MANAGER_KEY] = renamed(cleaned[MANAGER_KEY], names, anonymized_name)
    changes = cleaned.get(CHANGES_KEY)
    if isinstance(changes, dict) and isinstance(changes.get(MANAGER_KEY), list):
        changes = dict(changes)
        changes[MANAGER_KEY] = [
            renamed(value, names, anonymized_name) for value in changes[MANAGER_KEY]
        ]
        cleaned[CHANGES_KEY] = changes
    return cleaned


def subject_names(details: dict[str, Any]) -> set[str]:
    changes = details.get(CHANGES_KEY)
    values = changes.get(NAME_KEY) if isinstance(changes, dict) else None
    return {value for value in values or [] if isinstance(value, str)}


class SqlAlchemyAuditEraser:
    def __init__(self, session: AsyncSession, users: UserRepository) -> None:
        self._session = session
        self._users = users

    async def erase(self, user_id: UUID, anonymized_name: str) -> ErasureReport:
        names = await self._known_names(user_id)
        names.discard(anonymized_name)
        involved = or_(AuditLogModel.actor_id == user_id, AuditLogModel.subject_user_id == user_id)
        rows = 0
        async for model in self._batches(involved):
            before = (model.actor_name, model.actor_email, model.subject_name, model.details)
            details = json.loads(model.details)
            if model.actor_id == user_id:
                model.actor_name = anonymized_name
                model.actor_email = None
            if model.subject_user_id == user_id:
                model.subject_name = anonymized_name
                details = scrub_subject(details, anonymized_name)
            details = scrub_manager(details, names, anonymized_name)
            model.details = json.dumps(details, ensure_ascii=False)
            if (model.actor_name, model.actor_email, model.subject_name, model.details) != before:
                rows += 1
        if names:
            others = and_(AuditLogModel.action.in_(MANAGER_ACTIONS), not_(involved))
            async for model in self._batches(others):
                details = json.dumps(
                    scrub_manager(json.loads(model.details), names, anonymized_name),
                    ensure_ascii=False,
                )
                if details != model.details:
                    model.details = details
                    rows += 1
        await self._session.flush()
        return ErasureReport(TABLE, rows)

    async def _known_names(self, user_id: UUID) -> set[str]:
        names: set[str] = set()
        user = await self._users.get_by_id(user_id)
        if user is not None:
            names.add(user.full_name)
        actor_names = await self._session.scalars(
            select(AuditLogModel.actor_name).where(AuditLogModel.actor_id == user_id).distinct()
        )
        names.update(actor_names)
        subject_rows = await self._session.execute(
            select(AuditLogModel.subject_name, AuditLogModel.details).where(
                AuditLogModel.subject_user_id == user_id
            )
        )
        for subject_name, details in subject_rows:
            if subject_name:
                names.add(subject_name)
            names.update(subject_names(json.loads(details)))
        return names

    async def _batches(self, condition: ColumnElement[bool]) -> AsyncIterator[AuditLogModel]:
        last_id: UUID | None = None
        while True:
            statement = select(AuditLogModel).where(condition)
            if last_id is not None:
                statement = statement.where(AuditLogModel.id > last_id)
            batch = list(
                await self._session.scalars(statement.order_by(AuditLogModel.id).limit(BATCH_SIZE))
            )
            if not batch:
                return
            for model in batch:
                yield model
            await self._session.flush()
            last_id = batch[-1].id
